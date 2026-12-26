"""Side-quest progression and interactive dynamics. All world positions use local metres, +y south."""

import json
import math
import random
from pathlib import Path

from .challenges import choice_effects, puzzle_view, quest_challenge, task_challenge
from . import cases

ROOT = Path(__file__).resolve().parents[1]
BRIEFS = Path(__file__).resolve().parent
ART = ROOT / "assets" / "side quests"
MULTIPLIERS = (1.03, 1.07, 1.15)
MAX_MULTIPLIER = 4.0
WALK_RANGE = 4.0
DRIVE_RANGE = 15.0
CALLOUT_RANGE = 24.0
_CALLOUT_CACHE = {}

_HOMING_CUES = {
    "radio": (
        "♪ …далечно крчење на радио...",
        "♪ …се слуша коментатор, блиску си!",
        "♪ …чист пренос — радиото е баш тука!",
    ),
    "audio": (
        "♪ …придушен ритам од подрум...",
        "♪ …рефренот се слуша посилно!",
        "♪ …касетата крчи точно под овој прозорец!",
    ),
    "scent": (
        "Трага: лаеж во далечина...",
        "Трага: свежи траги по оградата, блиску си!",
        "Трага: црвениот поводник мора да е баш овде!",
    ),
}

_TAXI_SHOUTS_BAD = (
    "Полека, бе, мајсторе, ми се истурија пиперките!",
    "Леле, дупка! Колку години имаш возачка?!",
    "Не возиш рели, возиш комшика до Бисер!",
)
_TAXI_SHOUTS_GOOD = (
    "Е вака се вози! Меко ко по свила.",
    "Браво, мајсторе, ниедна торба не мрдна.",
)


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
            line = _trim_speech(f"Еј, дојди ваму! Имам работа — {title}" + ("" if title.endswith("?") else "!"))
    else:
        head = headings[task_index] if 0 <= task_index < len(headings) else title
        if not head.endswith("?"):
            head += "!"
        if kind == "choice":
            line = _trim_speech(f"Еј, дојди ваму! Време е да одлучиш — {head}")
        else:
            line = _trim_speech(f"Еј, тука сум! Пријди да се договориме — {head}")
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
        self.honor = 0
        self.hustle = 0
        self.flags = set()
        self.ranks = {}
        self.active = None
        self.modal = None
        self.page = 0
        self.notice = ""
        self.notice_time = 0.0
        self.debrief = None
        self.debrief_time = 0.0
        self._callout_key = None
        self._callout_cd = 0.0
        self._drive_prev = None
        self._taxi_cd = 0.0
        self._homing_cd = 0.0

    def save(self, sim):
        run = dict(self.active) if self.active else None
        if run and run["id"] in self.cars:
            car = self.cars[run["id"]]
            if car is sim.car:
                run["saved_car"] = True
            elif run.get("loan"):
                run["loan_pose"] = [car.x, car.y, car.h, car.health]
        return {
            "done": sorted(self.done),
            "closed": sorted(self.closed),
            "multiplier": self.multiplier,
            "honor": self.honor,
            "hustle": self.hustle,
            "flags": sorted(self.flags),
            "ranks": dict(self.ranks),
            "active": run,
        }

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
            self.multiplier = min(MAX_MULTIPLIER, float(mult))
        for rep in ("honor", "hustle"):
            val = data.get(rep)
            if isinstance(val, int) and not isinstance(val, bool):
                setattr(self, rep, val)
        if isinstance(data.get("flags"), list):
            self.flags = {v for v in data["flags"] if isinstance(v, str)}
        if isinstance(data.get("ranks"), dict):
            self.ranks = {k: v for k, v in data["ranks"].items()
                          if isinstance(k, str) and k in self.catalog and v in ("S", "A", "B")}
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
        self._init_step_challenge()
        if run.get("case"):
            self.open("case", key, index + 1)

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

    def step_challenge(self):
        if not self.active:
            return None
        return task_challenge(self.active["id"], self.active["index"])

    def carried_item(self):
        """Return the 3D item_id currently carried by the player, or None."""
        if not self.enabled or not self.active:
            return None
        return self.active.get("carried")

    def real_destination(self):
        """Return the exact objective coordinate (ignoring search-zone masking)."""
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

    def destination(self):
        """Return the GPS target: search-zone center for search steps, otherwise real destination."""
        sz = self.search_zone()
        if sz is not None:
            return (sz["cx"], sz["cy"])
        return self.real_destination()

    # ------------------------------------------------------------------
    # Search zones, homing, puzzles, micro-games, driving telemetry
    # ------------------------------------------------------------------

    def _valid_candidate_ground(self, x, y):
        w = self.world
        if abs(x) >= w.hx - 8 or abs(y) >= w.hy - 8:
            return False
        surf = getattr(w, "surface", None)
        if callable(surf):
            try:
                if surf(x, y) == 1:
                    return False
            except Exception:
                pass
        ped = getattr(w, "pedestrian_ground", None)
        if callable(ped):
            try:
                return bool(ped(x, y))
            except Exception:
                return True
        return True

    def _init_step_challenge(self):
        run = self.active
        if not run:
            return
        self._drive_prev = None
        spec = self.step_challenge()
        if not spec:
            return
        ckind = spec["kind"]
        if ckind == "search" and "search" not in run:
            at = self.real_destination()
            if at is None:
                return
            key, idx = run["id"], run["index"]
            rng = random.Random(f"sk242:search:{key}:{idx}")
            base_r = float(spec.get("radius", 26.0))
            if self.honor >= 3:
                base_r = max(18.0, base_r * 0.80)
            off_ang = rng.uniform(0.0, math.tau)
            off_d = rng.uniform(4.0, min(7.5, base_r * 0.28))
            cx, cy = at[0] + math.cos(off_ang) * off_d, at[1] + math.sin(off_ang) * off_d
            cands = [{
                "x": float(at[0]), "y": float(at[1]),
                "label": spec["real_label"], "hint": "", "real": True, "checked": False,
            }]
            decoys = list(spec.get("decoys", ()))
            for di, (dlabel, dhint) in enumerate(decoys):
                placed = None
                base_a = off_ang + math.tau * (di + 1) / (len(decoys) + 1)
                for attempt in range(18):
                    a = base_a + rng.uniform(-0.45, 0.45) + attempt * 0.35
                    r = rng.uniform(8.5, min(19.0, base_r * 0.75))
                    px, py = cx + math.cos(a) * r, cy + math.sin(a) * r
                    if all(distance((px, py), (c["x"], c["y"])) >= 6.5 for c in cands):
                        if self._valid_candidate_ground(px, py):
                            placed = (px, py)
                            break
                if placed is None:
                    continue
                cands.append({
                    "x": float(placed[0]), "y": float(placed[1]),
                    "label": dlabel, "hint": dhint, "real": False, "checked": False,
                })
            rng.shuffle(cands)
            run["search"] = {
                "cx": float(cx), "cy": float(cy), "radius": float(base_r),
                "prompt": spec.get("prompt", "Пребарај ја зоната"),
                "homing": spec.get("homing"),
                "candidates": cands,
            }
        elif ckind in ("fragile", "fragile_park", "taxi_mood") or spec.get("fragile"):
            run.setdefault("cargo", 100.0)
        elif ckind == "diag_test":
            run.setdefault("diag", {"speed": False, "brake": False, "turn": False})
        elif ckind == "overheat":
            run.setdefault("heat", 38.0)
            run.setdefault("sputter", 0.0)

    def search_zone(self):
        if not self.enabled or not self.active:
            return None
        sz = self.active.get("search")
        if sz is None or self.active.get("search_found"):
            return None
        return sz

    def in_search_zone(self, pos):
        sz = self.search_zone()
        if sz is None or pos is None:
            return False
        return distance(pos, (sz["cx"], sz["cy"])) <= sz["radius"]

    def homing_signal(self, pos):
        """Return (kind, strength_0_to_1, caption) for acoustic/signal homing steps, or None."""
        sz = self.search_zone()
        if sz is None or not sz.get("homing") or pos is None:
            return None
        real = next((c for c in sz["candidates"] if c["real"]), None)
        if real is None:
            return None
        d = distance(pos, (real["x"], real["y"]))
        max_d = max(sz["radius"] * 1.45, 36.0)
        strength = max(0.0, min(1.0, 1.0 - (d - 3.0) / max_d))
        cues = _HOMING_CUES.get(sz["homing"], _HOMING_CUES["audio"])
        tier = 2 if strength >= 0.78 else (1 if strength >= 0.42 else 0)
        return sz["homing"], strength, cues[tier]

    def active_minigame(self):
        if not self.enabled or not self.active:
            return None
        return self.active.get("mg")

    def wants_action_keys(self):
        return bool(self.meter() or self.active_minigame())

    def precision_bay(self):
        """Return (x, y, tight_r, label) when current step has a precision parking bay."""
        if not self.enabled or not self.active:
            return None
        spec = self.step_challenge()
        if spec and spec["kind"] in ("precision", "fragile_park"):
            at = self.real_destination()
            if at is not None:
                return (float(at[0]), float(at[1]), float(spec.get("tight_r", 6.0)),
                        spec.get("label", "Зона за паркирање"))
        return None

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
        self.active = {
            "id": key,
            "index": 0,
            "mistakes": 0,
            "honor_delta": 0,
            "hustle_delta": 0,
            "choice_delta": 0,
            "earned_flags": [],
        }
        cont = quest_challenge(key).get("continuity")
        if cont and cont["requires"] in self.flags:
            self.active["continuity_bonus"] = int(cont["bonus"])
            self.notify(cont["note"])
        self._init_step_challenge()
        self.review()

    def narration(self):
        """Return (cache_key, spoken_text) for the currently open modal, or (None, '')."""
        if self.modal is None:
            return None, ""
        mode, key, (title, intro, tasks) = self.modal
        page = self.page
        nkey = ("mission", mode, key, page)
        if mode == "case":
            case = self.active["case"]
            return (*nkey, case["kind"]), case["story"]
        if mode == "abandon":
            text = ("Понудата ќе се повлече." if self.active and self.active.get("committed")
                    else "Можеш пак да ја прифатиш понудата.")
            return nkey, text
        if mode == "puzzle" and self.active and self.active.get("puzzle"):
            puz = self.active["puzzle"]
            parts = [puz["title"], *puz["clues"], puz["question"]]
            parts.extend(f"Опција {i + 1}: {opt}" for i, opt in enumerate(puz["options"]))
            return ("mission", "puzzle", key, page), _join_speech(parts)
        if page == 0:
            return nkey, _join_speech([title, *intro.splitlines()])
        head, body, choices = tasks[page - 1]
        parts = [head, body]
        if mode == "choice" and choices:
            parts.extend(f"Избор {i + 1}: {label}" for i, label in enumerate(choices))
        return nkey, _join_speech(parts)

    def notify(self, message):
        self.notice, self.notice_time = message, 4.5

    def next_multiplier(self, quest):
        return min(MAX_MULTIPLIER, round(self.multiplier + MULTIPLIERS[quest["difficulty"] - 1] - 1, 2))

    def case_count(self, scene):
        return sum(f"desk_{key}" in self.flags for key, row in cases.CASES.items() if row[0] == scene)

    def submit_case(self, branch=None):
        run = self.active
        case = run["case"]
        kind, scene = case["kind"], case["scene"]
        thread = cases.THREADS[scene]
        count = self.case_count(scene)
        if kind == "decision":
            if branch not in (0, 1):
                return
            run["earned_flags"].append(f"{scene}_{branch}")
            run["hustle_delta" if branch else "honor_delta"] += 2
            run["case_cash"] += 400 if branch else 0
        else:
            if kind == "flight":
                if case["hits"] < 2:
                    return
            elif len(case["seen"]) < 3:
                case["message"] = "Прво прегледај ги сите три траги."
                return
            elif not cases.correct(case):
                case["tries"] += 1
                run["mistakes"] = run.get("mistakes", 0) + 1
                case["message"] = "Не се совпаѓа. Провери ги трагите или побарај помош."
                return
            if kind in ("repair", "rollers"):
                run["case"] = cases.build(run["id"], stage="rollers" if kind == "repair" else "register")
                return
            run["earned_flags"].append("desk_" + run["id"])
            run["case_cash"] = 300 + 100 * self.current()["difficulty"]
            if count == 2:
                case.update(kind="decision", story=thread[1])
                return
            if count == 5:
                sold = f"{scene}_1" in self.flags
                run["case_cash"] += 600 if sold else 1000
                run["case_ending"] = thread[5 if sold else 4]
        run.pop("case")
        self.review()

    def _sound_car(self, car):
        return car.health >= self.current().get("car", {}).get("health", 100) * .85

    def _compute_rank(self, sim):
        run = self.active
        mistakes = int(run.get("mistakes", 0))
        cargo = float(run.get("cargo", 100.0))
        loan = self.cars.get(run["id"])
        car_ok = loan is None or self._sound_car(loan)
        if run.get("race_damage_fail"):
            car_ok = False
        if mistakes == 0 and cargo >= 80.0 and car_ok:
            return "S", 0.25, "Беспрекорна изведба!"
        if mistakes <= 1 and cargo >= 55.0:
            return "A", 0.10, "Чиста работа!"
        return "B", 0.0, "Задачата е завршена."

    def finish(self, sim):
        quest = self.current()
        run = self.active
        key = quest["id"]
        self.done.add(key)
        self.multiplier = self.next_multiplier(quest)

        # Commit reputation & continuity flags
        h_d = int(run.get("honor_delta", 0))
        u_d = int(run.get("hustle_delta", 0))
        self.honor += h_d
        self.hustle += u_d
        for fl in run.get("earned_flags", ()):
            if fl:
                self.flags.add(fl)

        rank, mastery_rate, rank_line = self._compute_rank(sim)
        self.ranks[key] = rank

        # Base cash + choice delta (replaces flat choice_cash when authored choice ran)
        if run.get("choice_applied"):
            choice_cash = int(run.get("choice_delta", 0))
        else:
            choice_cash = quest.get("choice_cash", 0) if run.get("route") else 0
        cont_bonus = int(run.get("continuity_bonus", 0)) + run.get("case_cash", 0)
        prec_bonus = 250 if run.get("precision_ok") else 0
        cargo_penalty = 0.70 if run.get("cargo", 100.0) < 25.0 else 1.0

        # Reputation synergy
        rep_rate = 0.0
        if h_d > 0 and self.honor >= 3:
            rep_rate = 0.20 if self.honor >= 6 else 0.10
        elif u_d > 0 and self.hustle >= 3:
            rep_rate = 0.15

        subtotal = max(100, round((quest["cash"] + choice_cash + cont_bonus + prec_bonus) * cargo_penalty))
        bonus_cash = round(subtotal * (mastery_rate + rep_rate))
        base_cash = subtotal + bonus_cash

        x, y = sim.focus()[:2]
        if hasattr(sim, "award"):
            cash = sim.award(base_cash, x, y, kind="mission", mission=True)
        else:
            cash = max(0, round(base_cash * self.multiplier))
            sim.money += cash
            sim.ev("pay", x=x, y=y, amount=cash, mission=True)
        if quest.get("item"):
            self.give(sim, quest["item"])

        title = self.brief(key)[0]
        self.debrief = {
            "id": key,
            "title": title,
            "rank": rank,
            "rank_line": rank_line,
            "ending": run.get("case_ending"),
            "cash": cash,
            "mastery_pct": int(round(mastery_rate * 100)),
            "rep_pct": int(round(rep_rate * 100)),
            "multiplier": self.multiplier,
            "honor": self.honor,
            "hustle": self.hustle,
            "honor_delta": h_d,
            "hustle_delta": u_d,
            "done_count": len(self.done),
            "s_count": sum(1 for r in self.ranks.values() if r == "S"),
        }
        self.debrief_time = 12.0 if run.get("case_ending") else 6.5
        self.notify(f"Ранг {rank} · Завршена мисија  +{cash:,} ден.  (×{self.multiplier:,.2f})")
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
        self._drive_prev = None

    def fail(self, sim, reason=None):
        if self.active is None:
            return
        if self.active.get("committed"):
            self.closed.add(self.active["id"])
            self.notify(reason or "Мисијата пропадна. Понудата е повлечена.")
        else:
            self.notify(reason or "Мисијата пропадна. Можеш да пробаш пак.")
        self.end_run(sim)

    def advance(self, sim):
        run = self.active
        if run["index"] + 1 == len(self.current()["tasks"]):
            self.finish(sim)
            return
        keep = (
            "id", "index", "committed", "route", "loan", "chased", "carried",
            "mistakes", "honor_delta", "hustle_delta", "choice_delta", "choice_applied",
            "earned_flags", "continuity_bonus", "cargo", "precision_ok", "race_damage_fail",
            "case_cash", "case_ending",
        )
        self.active = {k: v for k, v in run.items() if k in keep}
        self.active["index"] += 1
        self._init_step_challenge()
        if self.active["index"] == cases.AFTER.get(run["id"], 1):
            self.active.setdefault("earned_flags", [])
            self.active.setdefault("honor_delta", 0)
            self.active.setdefault("hustle_delta", 0)
            self.active["case"] = cases.build(run["id"])
            self.open("case", run["id"], self.active["index"] + 1)
            return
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

    def _near_search_candidate(self, sim):
        sz = self.search_zone()
        if sz is None or not self.on_foot(sim):
            return None
        p = sim.focus()[:2]
        height = sim.walker.az
        best, best_d = None, WALK_RANGE + 0.6
        for cand in sz["candidates"]:
            if cand["checked"]:
                continue
            d = distance(p, (cand["x"], cand["y"]))
            if d <= best_d and (height is None or abs(height - self.world.ground_y(cand["x"], cand["y"])) < 2.5):
                best_d = d
                best = cand
        return best

    def at_step(self, sim, radius=WALK_RANGE):
        target = self.real_destination()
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
        if task is None:
            return ""
        if self.active_minigame():
            mg = self.active_minigame()
            if mg["kind"] == "wires":
                return "[1/2/3] Прекинувачи  ·  [Space] Тестирај"
            if mg["kind"] == "spotter":
                return "[Space] Означи цел!"
            return "[Space] Држи / контролирај"
        if (cand := self._near_search_candidate(sim)) is not None:
            return f"[F]  Провери: {cand['label']}"
        if not self.at_step(sim, 6 if task["kind"] == "board" else WALK_RANGE):
            return ""
        kind = task["kind"]
        if kind in ("target", "drive", "escape", "race", "tail", "park"):
            return ""
        if kind in ("basket", "warmup") and self.active.get("shooting"):
            if kind == "basket" and self.active.get("route") and not self.active.get("passed"):
                return "[E] Додај за чист шут  ·  [Space] Шутирај"
            return "[Space]  Шутирај"
        if kind == "hold" and self.active.get("watching"):
            return "Остани на означеното место"
        spec = self.step_challenge()
        if spec:
            if spec["kind"] == "puzzle":
                return "[F]  Истражи и заклучи"
            if spec["kind"] in ("steady", "wires", "tension", "spotter"):
                return {
                    "steady": "[F]  Почни прецизна работа",
                    "wires": "[F]  Отвори разводна кутија",
                    "tension": "[F]  Почни тивко сечење",
                    "spotter": "[F]  Почни набљудување",
                }[spec["kind"]]
        return self.requirements(sim, task) or {
            "look": "[F]  Разгледај", "get": "[F]  Земи", "talk": "[F]  Зборувај",
            "choice": "[F]  Избери", "tool": "[F]  Употреби алат", "crime": "[F]  Изврши задача",
            "board": "[F]  Влези во возилото", "hold": "[F]  Почни да набљудуваш",
            "basket": "[F]  Почни ја партијата", "warmup": "[F]  Почни со загревање",
        }[kind]

    def _start_minigame(self, spec):
        ck = spec["kind"]
        if ck == "steady":
            self.active["mg"] = {
                "kind": "steady",
                "prompt": spec["prompt"],
                "val": 0.25,
                "prog": 0.0,
                "duration": float(spec.get("duration", 3.0)),
                "band": list(spec.get("band", (0.36, 0.65))),
                "t": 0.0,
                "followup_puzzle": spec.get("followup_puzzle"),
            }
        elif ck == "spotter":
            self.active["mg"] = {
                "kind": "spotter",
                "prompt": spec["prompt"],
                "target": spec["target"],
                "passers": list(spec["passers"]),
                "step_s": float(spec.get("step_s", 2.0)),
                "t": 0.0,
                "idx": 0,
            }
        elif ck == "wires":
            self.active["mg"] = {
                "kind": "wires",
                "prompt": spec["prompt"],
                "labels": list(spec["labels"]),
                "target": list(spec["target"]),
                "state": [False, False, False],
                "hint": spec.get("hint", ""),
                "tries": 0,
                "status": "Избери прекинувачи со [1][2][3], па тестирај со [Space].",
            }
        elif ck == "tension":
            self.active["mg"] = {
                "kind": "tension",
                "prompt": spec["prompt"],
                "prog": 0.0,
                "duration": float(spec.get("duration", 3.2)),
                "cycle": float(spec.get("cycle", 4.2)),
                "watch_window": list(spec.get("watch_window", (2.5, 3.8))),
                "t": 0.0,
                "caught": False,
            }

    def _open_puzzle(self, spec):
        run = self.active
        run["puzzle"] = puzzle_view(run["id"], run["index"], spec)
        self.open("puzzle", run["id"], run["index"] + 1)

    def _complete_pickup_or_advance(self, sim, task, kind):
        if task.get("give"):
            self.give(sim, task["give"])
        elif kind == "get":
            from .items import item_for_task
            item_id = item_for_task(self.active["id"], self.active["index"], task)
            if item_id:
                self.active["carried"] = item_id
        if kind in ("tool", "crime") and task.get("crime"):
            self.crime(sim, task["crime"], *self.real_destination()[:2])
        self.advance(sim)

    def interact(self, sim):
        key = self.nearby_offer(sim)
        if key:
            self.open("offer", key)
            return True
        task = self.step()
        if task is None:
            return False
        if self.active_minigame():
            return False
        kind = task["kind"]
        if kind in ("target", "drive", "escape", "race", "tail", "park"):
            return False

        # Search-zone interaction (decoy vs real candidate)
        if self.search_zone() is not None:
            cand = self._near_search_candidate(sim)
            if cand is None:
                return False
            if not cand["real"]:
                cand["checked"] = True
                self.active["mistakes"] = self.active.get("mistakes", 0) + 1
                self.notify(cand["hint"] or "Не е ова — провери подалеку во зоната.")
                return True
            # Found the real item/clue!
            self.active["search_found"] = True
            spec = self.step_challenge() or {}
            if task.get("give"):
                self.give(sim, task["give"])
            elif kind == "get":
                from .items import item_for_task
                item_id = item_for_task(self.active["id"], self.active["index"], task)
                if item_id:
                    self.active["carried"] = item_id
            if spec.get("followup_puzzle"):
                self._open_puzzle(spec["followup_puzzle"])
                return True
            if spec.get("followup_spotter"):
                fsp = dict(spec["followup_spotter"])
                fsp["kind"] = "spotter"
                self._start_minigame(fsp)
                return True
            self.notify(f"Најдено: {cand['label']}!")
            self.advance(sim)
            return True

        if not self.at_step(sim, 6 if kind == "board" else WALK_RANGE):
            return False
        if self.active.get("puzzle"):
            self.open("puzzle", self.active["id"], self.active["index"] + 1)
            return True
        if (error := self.requirements(sim, task)):
            self.notify(error)
            return True

        spec = self.step_challenge()
        if spec and kind not in ("choice", "basket", "board", "warmup"):
            ck = spec["kind"]
            if ck == "puzzle":
                self._open_puzzle(spec)
                return True
            if ck in ("steady", "spotter", "wires", "tension"):
                self._start_minigame(spec)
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
            self._complete_pickup_or_advance(sim, task, kind)
        return True

    def answer_puzzle(self, sim, option_idx):
        """Process a player's answer to an active deduction/contradiction puzzle modal."""
        if not self.active or not self.active.get("puzzle"):
            return False
        puz = self.active["puzzle"]
        if not 0 <= option_idx < len(puz["options"]):
            return False
        if option_idx == puz["answer"]:
            solved_msg = puz.get("solved", "Точен заклучок!")
            if puz.get("flag"):
                self.active.setdefault("earned_flags", []).append(puz["flag"])
            self.active.pop("puzzle", None)
            self.modal = None
            self.notify(solved_msg)
            task = self.step()
            self._complete_pickup_or_advance(sim, task, task["kind"])
            return True
        if option_idx in puz["tried"]:
            return False
        puz["tried"].append(option_idx)
        self.active["mistakes"] = self.active.get("mistakes", 0) + 1
        puz["feedback"] = puz.get("wrong", "Не се совпаѓа — провери ги трагите!")
        self.notify(puz["feedback"])
        return False

    def choose(self, sim, index):
        task = self.step()
        cost = task.get("cost", 0) if index else 0
        # High street cred halves bribe/cash-out costs
        if cost > 0 and self.hustle >= 3:
            cost = cost // 2
        if sim.money < cost:
            self.notify(f"Ти требаат {cost} денари.")
            return
        sim.money -= cost
        if task.get("changes_route"):
            self.active["route"] = index
        # Apply authored asymmetric choice effects
        effs = choice_effects(self.active["id"], self.active["index"])
        if effs and 0 <= index < len(effs):
            eff = effs[index]
            self.active["choice_applied"] = True
            self.active["choice_delta"] = self.active.get("choice_delta", 0) + int(eff.get("cash", 0))
            self.active["honor_delta"] = self.active.get("honor_delta", 0) + int(eff.get("honor", 0))
            self.active["hustle_delta"] = self.active.get("hustle_delta", 0) + int(eff.get("hustle", 0))
            if eff.get("flag"):
                self.active.setdefault("earned_flags", []).append(eff["flag"])
            if eff.get("crime"):
                self.crime(sim, eff["crime"], *self.real_destination()[:2])
            if eff.get("note"):
                self.notify(eff["note"])
        self.modal = None
        if task["kind"] == "basket":
            self.active.update(shooting=True, elapsed=0.0, committed=True, score=0, shots=0,
                               suspicion=0.0, passed=False)
        else:
            self.advance(sim)

    def choice_badges(self):
        """Return short asymmetric consequence tags for current choice modal buttons, or None."""
        if not self.active:
            return None
        effs = choice_effects(self.active["id"], self.active["index"])
        return [e.get("tag", "") for e in effs] if effs else None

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
        x, y = self.real_destination()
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
                self.crime(sim, task["crime"], *self.real_destination()[:2])
            self.advance(sim)

    def meter(self):
        run = self.active
        if not self.enabled or not run or not run.get("shooting"):
            return None
        elapsed, shots = run.get("elapsed", 0.0), run.get("shots", 0)
        position = 1 - abs((elapsed * (1.2 + 0.14 * shots)) % 2 - 1)
        return position, 0.38 + 0.15 * math.sin(shots * 1.8), run.get("score", 0), shots

    def basketball(self, sim, dt, shoot, pass_key=False):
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
        warmup = self.step()["kind"] == "warmup"
        # Honest route: press [E] to pass/fake for an open look (wider scoring band!)
        if not warmup and run.get("route") and pass_key and not run.get("passed"):
            run["passed"] = True
            self.notify("Добро додавање! Чист шут — поширока зона!")
        if not shoot:
            return
        position, middle, score, shots = self.meter()
        diff = abs(position - middle)
        # Honest + passed widens sweet spots
        if not warmup and run.get("route") and run.get("passed"):
            w3, w2 = 0.22, 0.38
        else:
            w3, w2 = 0.16, 0.30
        pts = (1 if warmup else 3) if diff < w3 else (2 if not warmup and diff < w2 else 0)
        score += pts
        run.update(score=score, shots=shots + 1, passed=False)

        # Social suspicion on rigged route (route == 0)
        if not warmup and not run.get("route"):
            susp = float(run.get("suspicion", 0.0))
            if pts > 0:
                susp = max(0.0, susp - 8.0)
            elif diff <= 0.42:
                susp = min(100.0, susp + 8.0)
                self.notify("Тесно промаши. Сомнежот малку порасна.")
            else:
                susp = min(100.0, susp + 42.0)
                run["mistakes"] = run.get("mistakes", 0) + 1
                self.notify("Комшијата од осми: „Еј, ова намерно го утна!“")
            run["suspicion"] = susp
            if susp >= 100.0:
                self.fail(sim, "Те фатија како ја местиш партијата! Понудата е повлечена.")
                return

        achieved = score >= 11 if run.get("route") else score == 9
        if (warmup and score >= 2) or (not warmup and achieved):
            self.advance(sim)
        elif not warmup and (shots >= 5 or (not run.get("route") and score > 9)):
            self.fail(sim)

    def _update_minigame(self, sim, dt, shoot, hold_space, toggle_idx):
        run = self.active
        mg = run.get("mg")
        if mg is None:
            return
        if not self.at_step(sim, 12.0):
            run.pop("mg", None)
            self.notify("Се оддалечи — врати се да довршиш.")
            return
        kind = mg["kind"]
        task = self.step()
        if kind == "steady":
            mg["t"] += dt
            drift = -0.34 + 0.14 * math.sin(mg["t"] * 2.7)
            lift = 0.72 if hold_space else 0.0
            mg["val"] = max(0.0, min(1.0, mg["val"] + (drift + lift) * dt))
            lo, hi = mg["band"]
            if lo <= mg["val"] <= hi:
                mg["prog"] = min(mg["duration"], mg["prog"] + dt)
            else:
                mg["prog"] = max(0.0, mg["prog"] - dt * 0.35)
            if mg["prog"] >= mg["duration"]:
                f_puz = mg.get("followup_puzzle")
                run.pop("mg", None)
                if f_puz:
                    self._open_puzzle(f_puz)
                else:
                    self.notify("Одлично изведено!")
                    self._complete_pickup_or_advance(sim, task, task["kind"])
        elif kind == "spotter":
            mg["t"] += dt
            n = len(mg["passers"])
            mg["idx"] = int(mg["t"] // mg["step_s"]) % n
            if shoot:
                cur = mg["passers"][mg["idx"]]
                if cur == mg["target"]:
                    run.pop("mg", None)
                    self.notify("Го погоди моментот!")
                    self._complete_pickup_or_advance(sim, task, task["kind"])
                else:
                    run["mistakes"] = run.get("mistakes", 0) + 1
                    self.notify(f"Не е тој ({cur}) — почекај го вистинскиот!")
        elif kind == "wires":
            if toggle_idx in (0, 1, 2):
                mg["state"][toggle_idx] = not mg["state"][toggle_idx]
            if shoot:
                mg["tries"] += 1
                matches = sum(a == b for a, b in zip(mg["state"], mg["target"]))
                if matches == len(mg["target"]):
                    run.pop("mg", None)
                    self.notify("Струјното коло е средено беспрекорно!")
                    self._complete_pickup_or_advance(sim, task, task["kind"])
                else:
                    run["mistakes"] = run.get("mistakes", 0) + 1
                    hint = f" {mg['hint']}" if mg["tries"] >= 2 and mg.get("hint") else ""
                    mg["status"] = f"Погодени {matches}/3 прекинувачи.{hint}"
                    self.notify(mg["status"])
        elif kind == "tension":
            mg["t"] += dt
            phase = mg["t"] % mg["cycle"]
            w0, w1 = mg["watch_window"]
            watching = w0 <= phase <= w1
            mg["watching"] = watching
            if hold_space:
                if watching:
                    if not mg.get("caught"):
                        mg["caught"] = True
                        run["mistakes"] = run.get("mistakes", 0) + 1
                        self.notify("Те видоа! Пушти [Space] кога гледаат!")
                        if task.get("crime"):
                            self.crime(sim, task["crime"], *self.real_destination()[:2])
                    mg["prog"] = max(0.0, mg["prog"] - dt * 0.6)
                else:
                    mg["caught"] = False
                    mg["prog"] = min(mg["duration"], mg["prog"] + dt)
            else:
                mg["caught"] = False
            if mg["prog"] >= mg["duration"]:
                run.pop("mg", None)
                self.notify("Готово, без грешка!")
                self._complete_pickup_or_advance(sim, task, task["kind"])

    def _update_driving_dynamics(self, sim, dt):
        run = self.active
        spec = self.step_challenge()
        if not spec or sim.mode != "car" or sim.car is None or (
                run.get("loan") and sim.car is not self.cars.get(run["id"])):
            self._drive_prev = None
            return
        car = sim.car
        sp = float(getattr(car, "speed", 0.0))
        hd = float(getattr(car, "h", 0.0))
        hp = float(getattr(car, "health", 100.0))
        prev = self._drive_prev
        self._drive_prev = (sp, hd, hp)
        if prev is None or dt <= 1e-4:
            return
        p_sp, p_hd, p_hp = prev
        accel = (sp - p_sp) / dt
        yaw_rate = abs(math.remainder(hd - p_hd, math.tau)) / dt
        lat_g = sp * yaw_rate
        hp_drop = max(0.0, p_hp - hp)

        ck = spec["kind"]
        # 1. Fragile cargo / taxi passenger comfort
        if ck in ("fragile", "fragile_park", "taxi_mood") or spec.get("fragile"):
            cargo = float(run.get("cargo", 100.0))
            loss = hp_drop * 1.6
            if lat_g > 11.5:
                loss += (lat_g - 11.5) * dt * 2.2
            if accel < -12.0:
                loss += (-accel - 12.0) * dt * 1.4
            if loss > 0.0:
                prev_c = cargo
                cargo = max(0.0, cargo - loss)
                run["cargo"] = cargo
                if prev_c >= 75.0 > cargo:
                    self.notify("Внимавај! Товарот се растресе на кривината!")
                elif prev_c >= 40.0 > cargo:
                    self.notify("Полека! Товарот е сериозно оштетен!")
            if ck == "taxi_mood":
                self._taxi_cd = max(0.0, self._taxi_cd - dt)
                if self._taxi_cd <= 0.0:
                    if loss > 2.0:
                        msg = _TAXI_SHOUTS_BAD[int(run.get("taxi_i", 0)) % len(_TAXI_SHOUTS_BAD)]
                        run["taxi_i"] = run.get("taxi_i", 0) + 1
                        sim.ev("shout", text=msg, x=car.x, y=car.y, who="Муштерија", mission=True)
                        self._taxi_cd = 6.5
                    elif sp > 8.0 and cargo > 90.0 and not run.get("taxi_praised"):
                        run["taxi_praised"] = True
                        sim.ev("shout", text=_TAXI_SHOUTS_GOOD[0], x=car.x, y=car.y, who="Муштерија", mission=True)
                        self._taxi_cd = 9.0

        # 2. Mechanical road-test diagnostics (Quest 49)
        if ck == "diag_test":
            diag = run.setdefault("diag", {"speed": False, "brake": False, "turn": False})
            target_ms = float(spec.get("speed_kmh", 40.0)) / 3.6
            if not diag["speed"] and sp >= target_ms:
                diag["speed"] = True
                self.notify("✓ Тест 1/3 (Брзина): Се слуша метално тропање одзади!")
            if not diag["brake"] and p_sp >= 8.0 and accel <= -6.0:
                diag["brake"] = True
                self.notify("✓ Тест 2/3 (Кочење): Кочи право — предницата е здрава!")
            if not diag["turn"] and sp >= 5.0 and yaw_rate >= 0.72:
                diag["turn"] = True
                self.notify("✓ Тест 3/3 (Кривина): Дијагноза — лабав заден лим, не оска!")

        # 3. Overheating sputtering engine during Quest 03 pursuit
        if ck == "overheat" and run.get("chased"):
            heat = float(run.get("heat", 38.0))
            sput = float(run.get("sputter", 0.0))
            if sput > 0.0:
                sput = max(0.0, sput - dt)
                heat = max(62.0, heat - spec.get("cool_rate", 20.0) * 1.4 * dt)
                if hasattr(car, "vx") and hasattr(car, "vy"):
                    damp = max(0.4, 1.0 - 1.8 * dt)
                    car.vx *= damp
                    car.vy *= damp
                run["sputter"] = sput
            else:
                if sp > 13.5:
                    heat = min(105.0, heat + spec.get("heat_rate", 24.0) * dt)
                else:
                    heat = max(35.0, heat - spec.get("cool_rate", 20.0) * dt)
                if heat >= 100.0:
                    run["sputter"] = float(spec.get("sputter_s", 2.4))
                    run["mistakes"] = run.get("mistakes", 0) + 1
                    self.notify("Голфот прегреа и трокира! Пушти гас на кривините!")
            run["heat"] = heat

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
            at = self.real_destination()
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

    def update(self, sim, dt, shoot=False, hold_space=False, toggle_idx=-1, pass_key=False):
        if not self.enabled:
            return
        pos = sim.focus()[:2]
        self.notice_time = max(0.0, self.notice_time - dt)
        self.debrief_time = max(0.0, self.debrief_time - dt)
        if self.debrief_time <= 0.0:
            self.debrief = None
        self._callout_cd = max(0.0, self._callout_cd - dt)
        self._homing_cd = max(0.0, self._homing_cd - dt)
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

        # Acoustic/signal homing periodic caption feedback inside search zones
        if self.in_search_zone(pos) and self._homing_cd <= 0.0:
            hs = self.homing_signal(pos)
            if hs is not None and hs[1] > 0.25:
                self._homing_cd = 4.5
                sim.ev("shout", text=hs[2], x=pos[0], y=pos[1], who="Трага", mission=True)

        # Active micro-games (steady / spotter / wires / tension)
        if run.get("mg") is not None:
            self._update_minigame(sim, dt, shoot, hold_space, toggle_idx)
            return

        # Live vehicle physics dynamics (fragile cargo, diag test, overheat, taxi comfort)
        self._update_driving_dynamics(sim, dt)

        kind, dest = task["kind"], self.real_destination()
        spec = self.step_challenge()
        if kind in ("basket", "warmup"):
            self.basketball(sim, dt, shoot, pass_key=pass_key)
        elif kind == "hold" and run.get("watching"):
            if self.at_step(sim, 8):
                run["elapsed"] += dt
                if run["elapsed"] >= task.get("seconds", 5):
                    self.advance(sim)
            else:
                run.pop("watching", None)
        elif kind in ("drive", "park") or (kind == "board" and run.get("loan")):
            if self.arrive_in_car(sim, pos, dest, task, kind in ("park", "board")):
                if spec and spec["kind"] == "diag_test":
                    diag = run.get("diag", {})
                    if not all(diag.values()):
                        if self.notice_time <= 0.0:
                            self.notify("Заврши ги трите теста пред да се вратиш: брзина, кочење, кривина!")
                        return
                if spec and spec["kind"] in ("precision", "fragile_park"):
                    tight = float(spec.get("tight_r", 6.0))
                    if distance(pos, dest) <= tight and self._sound_car(sim.car):
                        run["precision_ok"] = True
                        self.notify("Мајсторско паркирање! (+250 ден. бонус)")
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
                        if spec and spec["kind"] == "race_clean":
                            if sim.car.health < spec.get("min_health", 85.0):
                                run["race_damage_fail"] = True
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
