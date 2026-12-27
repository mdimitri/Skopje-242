"""Headless street washer and container checks."""
import math
import sys
from pathlib import Path
from types import SimpleNamespace as NS

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import garbage
import streetwash
import vehicles


class Truck:
    kind = vehicles.WASHER
    x = y = h = gz = stuck = rev = 0
    v = 5


def test_wash():
    c = Truck()
    w = NS(_asphalt=lambda x, y: y >= 0, ground_y=lambda x, y: 0)
    sim = NS(w=w, traffic=NS(cars=[c]), parked={}, peds=NS(list=[]), mode="car")
    wash = streetwash.Wash()
    wash.update(sim, 0, 0, 0)
    assert len(wash.trail) == 2
    wide = list(streetwash.jets(c, 3.2))
    narrow = list(streetwash.jets(c, 0.4))
    assert len(wide) == 2 and wide[0][1] < 0 < wide[1][1]
    for (x,y,a,b), (x2,y2,a2,b2) in zip(wide,narrow):
        assert x == x2 and y == y2 and x > vehicles.HALF_L[c.kind]
        assert a2 > a and y < b2 < b
    for angle in (0, math.pi/2, math.pi, -math.pi/2):
        c.h = angle
        for x, y, a, b in streetwash.jets(c, 3.2):
            assert (b-y)*math.cos(angle) - (a-x)*math.sin(angle) > 0
    c.h = 0
    sim.peds.list.append(NS(x=5, y=3))
    assert 0 < streetwash.aim(sim, c) < 2
    sim.peds.list.clear()
    sim.parked[0] = NS(x=6, y=2, kind=0)
    assert streetwash.aim(sim, c) == 0
    sim.parked.clear()
    c.stuck = 1
    wash.update(sim, 19, 0, 0)
    assert not wash.active and len(wash.trail) == 2
    wash.update(sim, 20, 0, 0)
    assert not wash.trail
    st = dict(x=0, y=2, yaw=0, seed=10, cap=1.3)
    pieces = garbage.spill(w, st)
    assert pieces and pieces == garbage.spill(w, st)
    assert all(y >= 0 and math.hypot(x, y-2) < 5 for x, _, y, *_ in pieces)
    g = garbage.Garbage(sim, [st])
    assert g.fill(0) == 1.3
    g.emptied[0] = g.t
    assert g.fill(0) == 0


if __name__ == "__main__":
    test_wash()
