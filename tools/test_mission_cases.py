"""Independently solve the generated evidence and exercise persistent story branches."""

import json
import random
import re
import sys
from itertools import permutations, product
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from missions import cases, pigeon
from missions.logic import Missions


def numbers(line):
    return list(map(int, re.findall(r"-?\d+", line)))


def solve(c):
    kind = c["kind"]
    one, two, three = c["clues"]
    if kind == "order":
        a, e, d, b, f = c["answer"]
        return [
            list(p)
            for p in permutations(c["buttons"])
            if p.index(f) - p.index(a) == 4
            and p.index(b) - p.index(d) == 1
            and abs(p.index(e) - p.index(f)) != 1
            and abs(p.index(d) - p.index(a)) != 1
        ]
    if kind == "switch":
        answers = []
        for flags in product((False, True), repeat=6):
            lamps = set(c["lamps"])
            for i, pressed in enumerate(flags):
                if pressed:
                    lamps.symmetric_difference_update(c["wiring"][i])
            if len(lamps) == 6:
                answers.append([b for i, b in enumerate(c["buttons"]) if flags[i]])
        return answers
    if kind == "rollers":
        x, y, z = c["gauges"]
        return [
            [c["buttons"][i if v > 0 else i + 3] for i, v in enumerate((a, b, d)) for _ in range(abs(v))]
            for a, b, d in product(range(-4, 5), repeat=3)
            if (x + 2 * a - d, y + 2 * b - a, z + 2 * d - b) == (0, 0, 0)
        ]
    if kind == "seal":
        s, t = numbers(one)
        diff, other = numbers(two)
        total = numbers(three)[1]
        return [
            list(map(str, (a, b, d, e)))
            for a, b, d, e in permutations(range(10), 4)
            if a + b == s and d + e == t and a - d == diff and b - e == other and 2 * b + d == total
        ]
    if kind == "clock":

        def minutes(v):
            return v // 100 * 60 + v % 100

        x, a = numbers(one)
        y, b = numbers(two)
        now = minutes(numbers(three)[0])
        x = minutes(x) - 1440 * (minutes(x) > now)
        y = minutes(y) - 1440 * (minutes(y) > now)
        return [
            list(cases.clock(next(t for t in range(now + 1, now + 1441) if (t - x) % a == 0 and (t - y) % b == 0)))
        ]
    if kind == "bill":
        u, p = numbers(one)
        v, q = numbers(two)
        total, w, n = numbers(three)
        return [
            list(str(total - w * x - n * (p - u * x)))
            for x in range(1, p)
            if p - u * x > 0 and x + v * (p - u * x) == q
        ]
    if kind == "word":
        step = numbers(two)[0]
        code = one.split()[-1][::-1]
        return [
            [three[(three.index(ch) + (-step if i % 2 == 0 else step)) % len(three)] for i, ch in enumerate(code)]
        ]
    if kind == "repair":
        return [[dict(cases.FAULTS)[item.split(". ", 1)[1]] for clue in c["clues"] for item in clue.split(" / ")]]
    tag, day, _ = numbers(one)
    good = [item for item in c["buttons"] if numbers(item)[0] == tag and 0 <= day - numbers(item)[1] <= 4]
    _, first, second, third, fourth, last = cases.FORMS[kind]
    return [
        list(p)
        for p in permutations(good)
        if p[0].startswith(first)
        and p[-1].startswith(last)
        and next(i for i, v in enumerate(p) if v.startswith(second)) + 1
        == next(i for i, v in enumerate(p) if v.startswith(third))
        < next(i for i, v in enumerate(p) if v.startswith(fourth))
    ]


def test_cases():
    rng = random.Random(242)
    for k in cases.CASES:
        for _ in range(40):
            for stage in [None, "rollers", "register"] if cases.CASES[k][1] == "repair" else [None]:
                c = cases.build(k, rng, stage)
                if c["kind"] == "flight":
                    continue
                solutions = solve(c)
                assert len(solutions) == 1, (k, c, solutions)
                for label in solutions[0]:
                    assert label in c["buttons"]
                    cases.select(c, label)
                assert cases.correct(c), (k, c)


def test_flight():
    world = SimpleNamespace(ground_y=lambda x, z: 0, deck_h=lambda x, z: None)
    for fps, wind in product((30, 60, 120), (-0.62, 0.62)):
        c = cases.build("06")
        c["wind"] = wind
        for frame in range(24 * fps):
            if pigeon.update(c, world, 1 / fps, 0, 0, 0, frame % fps == 0, True):
                break
        assert c["hits"] == 2, c


def test_branches():
    world = SimpleNamespace(hx=6000, hy=4000, parked=[])
    sim = SimpleNamespace(car=None, money=0, focus=lambda: (0, 0), ev=lambda *args, **kw: None)
    m = Missions(world)
    m.give = lambda sim, item: None  # Weapon inventory is covered by test_side_quests.
    for scene, thread in cases.THREADS.items():
        for branch in (0, 1):
            m.reset()
            keys = [k for k, row in cases.CASES.items() if row[0] == scene and row[1] != "flight"]
            for k in keys[:6]:
                m.accept(k)
                for _ in range(cases.AFTER.get(k, 1)):
                    m.advance(sim)
                m.restore(sim, json.loads(json.dumps(m.save(sim))))
                assert m.modal[0] == "case"
                c = m.active["case"]
                c["seen"] = [0, 1, 2]
                m.submit_case()
                assert c["tries"] == 1
                while "case" in m.active and m.active["case"]["kind"] != "decision":
                    c = m.active["case"]
                    c["seen"] = [0, 1, 2]
                    for label in c["answer"]:
                        cases.select(c, label)
                    m.submit_case()
                if c["kind"] == "decision":
                    m.submit_case(branch)
                assert m.modal[0] == "review"
                m.finish(sim)
            assert m.case_count(scene) == 6
            assert m.debrief["ending"] == thread[4 + branch]
    m.restore(sim, {"multiplier": 1e10})
    assert m.multiplier == 4 and m.next_multiplier(m.catalog["03"]) == 4


if __name__ == "__main__":
    test_cases()
    test_flight()
    test_branches()
    print("Evidence, flight, save/restore and eight story endings passed.")
