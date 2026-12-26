"""Verify every brief, artwork slot, interactive challenge, and objective through the mission controller."""

import argparse
from collections import Counter
from pathlib import Path
import sys
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "src")]

from missions.challenges import CHALLENGES, choice_effects, task_challenge
from missions import cases, pigeon
from missions.logic import ART, MULTIPLIERS, Missions, distance


class _MockCar:
    def __init__(self):
        self.alive = True
        self.health = 100.0
        self.kind = 1
        self.h = 0.0
        self.x = 0.0
        self.y = 0.0
        self.vx = 0.0
        self.vy = 0.0

    @property
    def speed(self):
        return (self.vx * self.vx + self.vy * self.vy) ** 0.5


class Fixture:
    def __init__(self, world):
        self.w = world
        self.mode = "foot"
        self.walker = SimpleNamespace(health=100, cause="", z=0.0, az=None, weapon="fist", guns={})
        self.riding = self.train_ride = self.jack = None
        self.money = 2000
        self.car = _MockCar()
        self.bodies = []
        self.wanted = SimpleNamespace(level=0, pending=[], active=True, crime=self.report)
        self.crimes = []
        self.events = []
        self.at = (0, 0)
        self.guns = {}

    def report(self, kind, x, y):
        self.crimes.append(kind)

    def focus(self):
        return *self.at[:2], 0, 0

    def ev(self, kind, **data):
        self.events.append((kind, data))

    def _board(self, car):
        self.mode, self.car = "car", car


def zero(x, y):
    return 0


def _solve_puzzle(m, sim):
    assert m.modal is not None and m.modal[0] == "puzzle"
    assert m.narration()[1]
    puz = m.active["puzzle"]
    assert len(puz["options"]) == 3
    ans = puz["answer"]
    assert m.answer_puzzle(sim, ans)


def _complete_minigame(m, sim):
    mg = m.active_minigame()
    assert mg is not None
    mk = mg["kind"]
    if mk == "steady":
        lo, hi = mg["band"]
        mid = (lo + hi) * 0.5
        for _ in range(120):
            if not m.active_minigame():
                break
            hold = m.active_minigame()["val"] < mid
            m.update(sim, 0.05, False, hold, -1, False)
    elif mk == "spotter":
        for _ in range(80):
            cur_mg = m.active_minigame()
            if not cur_mg:
                break
            if cur_mg["passers"][cur_mg["idx"]] == cur_mg["target"]:
                m.update(sim, 0.05, True, False, -1, False)
                break
            m.update(sim, 0.25, False, False, -1, False)
    elif mk == "wires":
        tgt = list(mg["target"])
        for idx, want in enumerate(tgt):
            if want:
                m.update(sim, 0.05, False, False, idx, False)
        m.update(sim, 0.05, True, False, -1, False)
    elif mk == "tension":
        for _ in range(200):
            cur_mg = m.active_minigame()
            if not cur_mg:
                break
            phase = cur_mg["t"] % cur_mg["cycle"]
            w0, w1 = cur_mg["watch_window"]
            safe = not (w0 <= phase <= w1)
            m.update(sim, 0.05, False, safe, -1, False)
    assert m.active_minigame() is None, (mk, m.active)
    if m.modal is not None and m.modal[0] == "puzzle":
        _solve_puzzle(m, sim)


def run_quest(world, key, *, honest=False, pre_flags=()):
    sim = Fixture(world)
    m = Missions(world)
    m.flags.update(pre_flags)
    q = m.catalog[key]
    sim.at = q["start"]
    m.sync_cars(sim, sim.at)
    assert m.interact(sim) and m.modal[:2] == ("offer", key)
    assert m.narration()[1]
    m.accept(key)
    assert m.modal[0] == "review" and m.page == 1
    assert m.narration()[1]
    m.review()
    assert m.modal[0] == "review"
    m.modal = None
    for i, t in enumerate(q["tasks"]):
        assert m.active["index"] == i, (key, i, m.active)
        kind = t["kind"]
        spec = task_challenge(key, i)
        sim.at = m.real_destination()
        sim.mode = "foot"
        if kind in ("drive", "park", "race", "tail"):
            sim.mode = "car"
            sim.car.vx = sim.car.vy = 0.0
            if t.get("loan"):
                assert sim.car is m.cars[key]
            if spec and spec["kind"] == "diag_test":
                # Verify arriving early before diagnostics does NOT advance
                m.update(sim, 0.1)
                assert m.active["index"] == i and not all(m.active["diag"].values())
                # Move away from checkpoint to run the 3 mechanical road tests cleanly
                dest_xy = sim.at
                sim.at = (dest_xy[0] + 40.0, dest_xy[1])
                sim.car.vx, sim.car.vy = 13.0, 0.0
                m.update(sim, 0.1)
                sim.car.vx = 13.0
                m.update(sim, 0.1)
                sim.car.vx = 4.0
                m.update(sim, 0.1)
                sim.car.vx = 7.0
                m.update(sim, 0.1)
                sim.car.h += 0.35
                m.update(sim, 0.1)
                assert all(m.active["diag"].values()), m.active["diag"]
                sim.at = dest_xy
                sim.car.vx = sim.car.vy = 0.0
            if kind == "race":
                for p in t["route"]:
                    sim.at = p
                    m.update(sim, .1)
            elif kind == "tail":
                m.update(sim, .1)
                assert m.active["committed"]
                sim.at = (sim.at[0] + 105, sim.at[1])
                m.update(sim, 2.1)
            else:
                m.update(sim, .1)
        elif kind == "escape":
            sim.wanted.level = 1
            m.update(sim, .1)
            assert m.active["index"] == i
            sim.wanted.level = 0
            m.update(sim, .1)
        elif kind == "target":
            x, y = sim.at
            assert m.shot((x - 1, y), (x + 1, y), False) is None
            assert m.shot((x - 1, y + 3), (x + 1, y + 3), True) is None
            assert m.shot((x - 1, y), (x + 1, y), True) == .5
            m.hit_target(sim)
        else:
            if kind == "tool":
                assert m.interact(sim)
                assert m.active["index"] == i
                assert t["item"] in sim.walker.guns
                sim.walker.weapon = t["item"]
            assert m.interact(sim), (key, i, kind, spec)
            if m.modal is not None and m.modal[0] == "puzzle":
                _solve_puzzle(m, sim)
            elif m.active_minigame() is not None:
                _complete_minigame(m, sim)
            elif kind in ("choice", "basket"):
                assert m.modal[0] == "choice" and m.narration()[1]
                m.choose(sim, int(honest))
            if kind == "hold" and m.active and m.active.get("watching"):
                m.update(sim, t.get("seconds", 5))
            if kind in ("basket", "warmup"):
                for n in range(4 if honest and kind == "basket" else 3 if kind == "basket" else 2):
                    _, center, _, shots = m.meter()
                    m.active["elapsed"] = (center + (.21 if n == 3 else 0)) / (1.2 + .14 * shots)
                    m.update(sim, 0, True, False, -1, honest and kind == "basket")
            if kind == "board" and t.get("delivery"):
                sim.at = m.real_destination()
                m.update(sim, .1)
        if i+1 == cases.AFTER.get(key, 1):
            assert m.modal[0] == "case" and m.narration()[1]
            while m.modal[0] == "case":
                c = m.active["case"]
                if c["kind"] == "flight":
                    c["hits"] = 2
                else:
                    c["seen"] = [0, 1, 2]
                    for label in c["answer"]:
                        cases.select(c, label)
                    assert cases.correct(c)
                m.submit_case()
        if m.active:
            assert m.modal is not None and m.modal[0] == "review" and m.page == i + 2, (key, i, m.modal)
            assert m.narration()[1]
            saved = m.save(sim)
            m.restore(sim, saved)
            assert m.active["index"] == i + 1
    assert m.active is None and m.done == {key}
    assert m.ranks.get(key) in ("S", "A", "B")
    assert m.debrief is not None and m.debrief["rank"] == m.ranks[key]
    assert not m.offer(key) and q["start"] not in list(m.pins())
    assert m.multiplier == MULTIPLIERS[q["difficulty"] - 1]
    pay_events = [d["amount"] for event, d in sim.events if event == "pay"]
    assert len(pay_events) == 1 and pay_events[0] > 0, (key, pay_events)
    saved = m.save(sim)
    m.restore(sim, saved)
    assert m.active is None and m.done == {key} and m.ranks.get(key) in ("S", "A", "B")
    return sim, m


def test_interactive_edge_cases(world):
    """Explicitly exercise decoy rejection, puzzle wrong-guess retry, overheat sputter,
    fragile cargo jolts, basketball suspicion, and cross-quest continuity."""
    # 1. Search zone decoy rejection + real pickup + homing signal (Quest 16)
    sim = Fixture(world)
    m = Missions(world)
    m.accept("16")
    m.modal = None
    sim.at = m.real_destination()
    assert m.interact(sim)  # talk step 0 -> advances to search step 1
    m.modal = None
    sz = m.search_zone()
    assert sz is not None and sz["homing"] == "radio"
    decoy = next(c for c in sz["candidates"] if not c["real"])
    real = next(c for c in sz["candidates"] if c["real"])
    sim.at = (decoy["x"], decoy["y"])
    assert m.in_search_zone(sim.at)
    assert m.homing_signal(sim.at) is not None
    assert m.interact(sim)
    assert decoy["checked"] is True and m.active["mistakes"] == 1 and m.active["index"] == 1
    sim.at = (real["x"], real["y"])
    assert m.interact(sim)
    assert m.active["index"] == 2

    # 2. Puzzle wrong-answer retry without failing (Quest 01)
    sim = Fixture(world)
    m = Missions(world)
    m.accept("01")
    m.modal = None
    sim.at = m.real_destination()
    assert m.interact(sim) and m.modal[0] == "puzzle"
    puz = m.active["puzzle"]
    wrong_idx = (puz["answer"] + 1) % 3
    assert not m.answer_puzzle(sim, wrong_idx)
    assert m.active["mistakes"] == 1 and wrong_idx in puz["tried"] and m.modal[0] == "puzzle"
    assert m.answer_puzzle(sim, puz["answer"])
    assert m.active["index"] == 1 and "debar_receipt" in m.active["earned_flags"]

    # 3. Basketball rigged suspicion blowup (Quest 02)
    sim = Fixture(world)
    m = Missions(world)
    m.accept("02")
    m.modal = None
    sim.at = m.real_destination()
    m.interact(sim); m.modal = None  # step 0 search real
    sim.at = m.real_destination()
    m.interact(sim)  # step 1 warmup
    for _ in range(2):
        _, c, _, sh = m.meter()
        m.active["elapsed"] = c / (1.2 + 0.14 * sh)
        m.update(sim, 0, True)
    m.modal = None
    sim.at = m.real_destination()
    m.interact(sim)  # step 2 basket choice
    m.choose(sim, 0)  # rigged 9-pt route
    for _ in range(3):
        _, c, _, sh = m.meter()
        far = 0.99 if c < 0.5 else 0.01
        m.active["elapsed"] = far / (1.2 + 0.14 * sh)
        m.update(sim, 0, True)
    assert m.active is None and "02" in m.closed

    # 4. Overheating engine sputter during pursuit (Quest 03)
    sim = Fixture(world)
    m = Missions(world)
    sim.at = m.catalog["03"]["start"]
    m.sync_cars(sim, sim.at)
    m.accept("03")
    m.modal = None
    m.interact(sim)  # board
    sim.at = m.real_destination()
    m.update(sim, 0.1); m.modal = None  # delivery
    sim.mode = "foot"
    sim.at = m.real_destination()
    m.interact(sim); m.modal = None  # talk -> step 2 tail (overheat)
    sim.mode = "car"
    sim.at = m.real_destination()
    sim.car.vx, sim.car.vy = 18.0, 0.0
    m.update(sim, 0.1)  # starts chased
    if not m.rivals:
        # In mock world (nearest_drive_point returns None), attach a close pursuer so pursuit stays active
        pursuer = SimpleNamespace(alive=True, x=sim.at[0] - 15.0, y=sim.at[1], h=0.0, ctl=None,
                                  locked=True, quest_car=None, model=None)
        sim.bodies.append(pursuer)
        m.rivals.append(pursuer)
    for _ in range(35):
        sim.car.vx, sim.car.vy = 18.0, 0.0
        m.update(sim, 0.1)
    assert m.active["heat"] >= 62.0 and (m.active["sputter"] > 0.0 or m.active["mistakes"] >= 1)

    # 5. Fragile cargo damage on harsh cornering (Quest 18)
    sim = Fixture(world)
    m = Missions(world)
    sim.at = m.catalog["18"]["start"]
    m.sync_cars(sim, sim.at)
    m.accept("18")
    m.modal = None
    m.interact(sim); m.modal = None  # board -> fragile_park step 1
    sim.mode = "car"
    sim.car.vx, sim.car.vy = 16.0, 0.0
    m.update(sim, 0.1)
    sim.car.h += 0.25  # sharp lateral g
    m.update(sim, 0.1)
    assert m.active["cargo"] < 100.0

    # 6. Cross-quest continuity bonus (Q01 -> Q07) & asymmetric reputation
    sim1, m1 = run_quest(world, "01", honest=True)
    assert "debar_receipt" in m1.flags and m1.honor > 0
    sim7_plain, _ = run_quest(world, "07", honest=False)
    sim7_cont, _ = run_quest(world, "07", honest=False, pre_flags=("debar_receipt",))
    pay_plain = [d["amount"] for e, d in sim7_plain.events if e == "pay"][0]
    pay_cont = [d["amount"] for e, d in sim7_cont.events if e == "pay"][0]
    assert pay_cont > pay_plain, (pay_plain, pay_cont)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--world", type=Path)
    p.add_argument("--skip-art", action="store_true")
    args = p.parse_args()
    if args.world:
        from world import World
        world = World(str(args.world))
    else:
        world = SimpleNamespace(hx=6000, hy=4000, parked=[], ground_y=zero, nearest_drive_point=lambda *a: None)
    m = Missions(world)
    assert len(m.catalog) == 50
    assert set(m.catalog) == set(cases.CASES)
    if args.world:
        for i in range(551):
            s, side, _ = pigeon.runner(i / 10)
            for offset in (0, -.58, .58):
                x, z = pigeon.point(s, side + offset)
                assert world.surface(x, z) != 1 or world.deck_h(x, z) is not None, (s, x, z)
                if s > 2:
                    assert world.deck_h(x, z) is not None, (s, x, z)
    assert len(CHALLENGES) == 50
    assert set(CHALLENGES.keys()) == set(m.catalog.keys())
    assert len(list(m.pins())) == 50
    distances = [distance(q["start"], r["start"]) for q in m.catalog.values()
                 for r in m.catalog.values() if q is not r]
    assert min(distances) >= 24
    kinds = Counter()
    ckinds = Counter()
    art_count = 0
    if not args.skip_art:
        from PIL import Image
        from hashlib import sha256
        hashes = set()
    for key, q in m.catalog.items():
        title, lead, tasks = m.brief(key)
        assert title and lead
        assert 3 <= len(q["tasks"]) == len(tasks) <= 5, (key, tasks)
        # Ensure every quest has at least one authored interactive task challenge
        assert CHALLENGES[key].get("tasks"), f"Quest {key} has no interactive challenge!"
        for ti, (task, (heading, instruction, choices)) in enumerate(zip(q["tasks"], tasks)):
            assert heading and instruction
            assert len(choices) == (2 if task["kind"] in ("basket", "choice") else 0), (key, task)
            if task["kind"] in ("choice", "basket"):
                effs = choice_effects(key, ti)
                assert effs and len(effs) == 2, f"Missing asymmetric choice effects for {key}:{ti}"
            spec = task_challenge(key, ti)
            if spec:
                ckinds[spec["kind"]] += 1
            kinds[task["kind"]] += 1
            if task["kind"] == "race":
                assert all(distance(a, b) >= 30 for a, b in zip(task["route"], task["route"][1:]))
            if args.world:
                surface = world.surface(*task["at"])
                assert surface != 1, (key, task)
                if task["kind"] not in ("drive", "board", "race", "tail", "park", "escape"):
                    assert world.pedestrian_ground(*task["at"]), (key, task)
                for at in task.get("route", []):
                    assert world.surface(*at) == 3
        if args.world and not q.get("car"):
            assert world.pedestrian_ground(*q["start"])
        if not args.skip_art:
            for page in range(len(tasks) + 1):
                path = ART / key / f"{page}.jpg"
                digest = sha256(path.read_bytes()).digest()
                assert digest not in hashes, path
                hashes.add(digest)
                with Image.open(path) as image:
                    assert image.width >= 700 and image.height >= 440, path
                    image.verify()
                art_count += 1
        run_quest(world, key)
    run_quest(world, "02", honest=True)
    run_quest(world, "03", honest=True)
    run_quest(world, "24", honest=True)
    run_quest(world, "49", honest=True)
    test_interactive_edge_cases(world)

    # Failure, commitment, and old-save backward compatibility checks
    sim = Fixture(world)
    m.accept("01")
    m.fail(sim)
    assert m.offer("01")
    m.accept("02")
    m.active["committed"] = True
    m.fail(sim)
    assert "02" in m.closed and not m.offer("02")
    m.restore(sim, {})
    assert m.multiplier == 1 and not m.closed and m.honor == 0 and m.hustle == 0 and not m.flags and not m.ranks
    print(f"{len(m.catalog)} quests; {sum(kinds.values())} objectives; {sum(ckinds.values())} interactive challenges; {art_count} artwork files checked")
    print(f"Start spacing: minimum {min(distances):.0f} m. Challenges: {dict(ckinds)}")


if __name__ == "__main__":
    main()
