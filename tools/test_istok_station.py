"""Run against the full built city and installed Ultra railway, from the repository root."""

import math
import sys
import numpy as np

sys.path.insert(0, "src")
import actors
import istrail
import trains
from world import World


def walk(w, start, end, height, rot=istrail.ROT, origin=istrail.CENTRE):
    a, b = [rot @ p + origin for p in (start, end)]
    wk = actors.Walker(*a, math.atan2(*(b - a)[::-1]))
    wk.az = height
    for _ in range(1200):
        wk.update(1 / 60, 0, 1, False, w)
        if math.dist((wk.x, wk.y), b) < 0.15:
            print(start, end, round(wk.az, 3))
            return wk.az
        if np.dot(np.array([wk.x, wk.y]) - b, b - a) > 0.3:
            break
    raise AssertionError((start, end, (np.array([wk.x, wk.y]) - origin) @ rot, wk.az))


def main():
    w = World("data/cache/world")
    assert set(w.rail_stops) == {"Скопје", "Лисиче", "Маџари"}
    for z in (-34.5, -16, 4.9):
        assert walk(w, (-13, z), (14, z), 0) == 11.42
        assert walk(w, (14, z), (-13, z), 11.42) == 0
    for u, v in [
        ((-1, -51), (-1, -39)),
        ((-31, -37), (-31, -22)),
        ((-49, 0), (13, 0)),
        ((-1, 50), (-1, 39)),
        ((-31, 37), (-31, 22)),
        ((21, 0), (13, 0)),
    ]:
        assert walk(w, u, v, w.ground_y(*(istrail.ROT @ u + istrail.CENTRE))) == 0
    for n, x, z, a in w.stations:
        if n not in w.rail_stops:
            continue
        ex, ez, y = w.rail_stops[n]
        print(n, w.level(ex, ez, y, True), y)
        assert abs(w.level(ex, ez, y, True) - y) < 0.06
        if n == "Скопје":
            continue
        r = np.array([[math.cos(a), -math.sin(a)], [math.sin(a), math.cos(a)]])
        o = np.array([x, z])
        k = 1 if n == "Лисиче" else -1
        for sign in (-1, 1):
            u, v = (0, 18.3 if k == 1 else -22.68), (0, 0.1)
            if sign < 0:
                u, v = v, u
            h = w.level(*(r @ u + o), y + 0.2, True)
            walk(w, u, v, h, r, o)
    for i in range(16):
        z = -41.25 + i * 5.5
        assert walk(w, (-62.6, z), (-65.35, z), 0.16) == 0.16
    sim = trains.Trains(w)
    count = 0
    for ln in sim.lines:
        s, d = ln.project(*istrail.CENTRE)
        if d > 50:
            continue
        count += 1
        for dx in (-130, 0, 130):
            x, z, y, h = ln.at(s + dx)
            p = (np.array([x, z]) - istrail.CENTRE) @ istrail.ROT
            assert abs(y - 10.74) < 0.001 and min(abs(p[1] - v) for v in istrail.TRACKS) < 0.001
    assert count >= 2
    # A stopped carriage must block the platform level and allow movement below it.
    ln = sim.lines[0]
    s, d = ln.project(*istrail.CENTRE)
    assert d < 10
    x, z, y, h = ln.at(s)
    t = trains.Train(ln, s + trains.CAR_L / 2, 1)
    t.wait, t.v, t.last_stop = 10.0, 0.0, s
    sim.trains = [t]
    actor = actors.Walker(x, z, h)
    passenger = object.__new__(actors.Sim)
    passenger.walker, passenger.trains = actor, sim
    actor.az = 0.0
    sim.keep_clear(actor)
    assert (actor.x, actor.y) == (x, z) and passenger.boardable_train() is None
    actor.az = 11.42
    sim.keep_clear(actor)
    assert math.dist((actor.x, actor.y), (x, z)) > 1.87
    assert passenger.boardable_train()[0] is t
    print("Station checks passed")


if __name__ == "__main__":
    main()
