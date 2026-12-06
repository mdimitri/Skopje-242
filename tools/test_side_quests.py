"""Verify every brief, artwork slot and objective through the mission controller."""

import argparse
from collections import Counter
from pathlib import Path
import sys
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "src")]

from missions.logic import ART, MULTIPLIERS, Missions, distance


class Fixture:
    def __init__(self, world):
        self.w = world
        self.mode = "foot"
        self.walker = SimpleNamespace(health=100, cause="", z=0.0, az=0.0, weapon="fist", guns={})
        self.riding = self.train_ride = self.jack = None
        self.money = 2000
        self.car = SimpleNamespace(alive=True, health=100, speed=0.0, kind=1, h=0.0)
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


def run_quest(world, key, *, honest=False):
    sim = Fixture(world)
    m = Missions(world)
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
        sim.at = m.destination()
        sim.mode = "foot"
        if kind in ("drive", "park", "race", "tail"):
            sim.mode = "car"
            sim.car.vx = sim.car.vy = 0.0
            if t.get("loan"):
                assert sim.car is m.cars[key]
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
            assert m.interact(sim), (key, i, kind)
            if kind in ("choice", "basket"):
                assert m.modal[0] == "choice" and m.narration()[1]
                m.choose(sim, int(honest))
            if kind == "hold":
                m.update(sim, t.get("seconds", 5))
            if kind in ("basket", "warmup"):
                for n in range(4 if honest and kind == "basket" else 3 if kind == "basket" else 2):
                    _, center, _, shots = m.meter()
                    m.active["elapsed"] = (center + (.21 if n == 3 else 0)) / (1.2 + .14 * shots)
                    m.update(sim, 0, True)
            if kind == "board" and t.get("delivery"):
                sim.at = m.destination()
                m.update(sim, .1)
        if m.active:
            assert m.modal is not None and m.modal[0] == "review" and m.page == i + 2
            assert m.narration()[1]
            saved = m.save(sim)
            m.restore(sim, saved)
            assert m.active["index"] == i + 1
    assert m.active is None and m.done == {key}
    assert not m.offer(key) and q["start"] not in list(m.pins())
    assert m.multiplier == MULTIPLIERS[q["difficulty"] - 1]
    base_cash = q["cash"] + (q.get("choice_cash", 0) if honest and any(t.get("changes_route") for t in q["tasks"]) else 0)
    expected_cash = max(0, round(base_cash * m.multiplier))
    pay_events = [d["amount"] for event, d in sim.events if event == "pay"]
    assert pay_events == [expected_cash], (key, pay_events, expected_cash)
    m.restore(sim, m.save(sim))
    assert m.active is None and m.done == {key}
    return sim, m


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
    assert len(list(m.pins())) == 50
    distances = [distance(q["start"], r["start"]) for q in m.catalog.values()
                 for r in m.catalog.values() if q is not r]
    assert min(distances) >= 24
    kinds = Counter()
    art_count = 0
    if not args.skip_art:
        from PIL import Image
        from hashlib import sha256
        hashes = set()
    for key, q in m.catalog.items():
        title, lead, tasks = m.brief(key)
        assert title and lead
        assert 3 <= len(q["tasks"]) == len(tasks) <= 5, (key, tasks)
        for task, (heading, instruction, choices) in zip(q["tasks"], tasks):
            assert heading and instruction
            assert len(choices) == (2 if task["kind"] in ("basket", "choice") else 0), (key, task)
            kinds[task["kind"]] += 1
            if task["kind"] == "race":
                assert all(distance(a, b) >= 30 for a, b in zip(task["route"], task["route"][1:]))
            if args.world:
                surface = world.surface(*task["at"])
                assert surface != 1, (key, task)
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
    sim = Fixture(world)
    m.accept("01")
    m.fail(sim)
    assert m.offer("01")
    m.accept("02")
    m.active["committed"] = True
    m.fail(sim)
    assert "02" in m.closed and not m.offer("02")
    m.restore(sim, {})
    assert m.multiplier == 1 and not m.closed
    print(f"{len(m.catalog)} quests; {sum(kinds.values())} objectives; {art_count} artwork files checked")
    print(f"Start spacing: minimum {min(distances):.0f} m. Objective types: {', '.join(kinds)}")


if __name__ == "__main__":
    main()
