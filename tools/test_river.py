"""The things that drift down the river: every model, the crews and lines, and an hour of drifting past piers and between banks."""
import math
import os
import random
import sys
from types import SimpleNamespace as NS

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
import river        # noqa: E402
import riverart     # noqa: E402
import riverlife    # noqa: E402
import surfacepack  # noqa: E402
import vehicles     # noqa: E402

WIDE, PIERS = 17., [(30., 4., 1.4), (30., 16., 1.4), (90., 27., 2.)]


class World:
    """One bend of river, 34 m wide, in a map of 800 m."""
    hx = hy = 400.
    cell, ncx, ncy, hgt, qidx = 2., 400, 400, None, None
    posts = [(x, z, r, -20., 20.) for x, z, r in PIERS]

    def __init__(self):
        x = np.arange(-390., 390., 5.)
        self.wlines = [{"w": 34., "pts": np.column_stack([x, 40 * np.sin(x / 120.)])}]
        z, x = np.mgrid[0:400, 0:400] * 2. - 399.
        self.surf = (abs(z - 40 * np.sin(x / 120.)) < WIDE).astype(np.uint8).tobytes()

    def th_v(self, x, z):
        return np.full(np.shape(x), -6.6)

    def th(self, x, z):
        return -6.6

    def wet(self, x, z, y):
        return bool(self.course.wet(x, z))


def models():
    assert len(riverart.THINGS) >= 100
    for key, t in riverart.THINGS.items():
        pos, nor, col = riverart.arrays(key)
        assert len(pos) == len(nor) == len(col) and len(pos) % 3 == 0 and np.isfinite(pos).all() and np.isfinite(nor).all(), key
        assert len(pos) < 3 * 6000 and pos[:, 1].min() < .06 and pos[:, 1].max() > .02, key         # in the water, not over it and not under it
        assert t.role in surfacepack.EXPANDED_FAMILIES, key
        assert all(c[0] in vehicles.PED_IDS and c[5] in (None, "sit", "sit_cross") for c in t.crew), key
        assert not t.crew or t.says, key
        assert all(len(s) <= 90 for s in t.says), key                                       # main.say leaves longer ones out
    assert set(riverlife.VOICES) <= set(riverart.THINGS)
    print("models:", len(riverart.THINGS), "ok")


def scrolling():
    course = river.Course(World())
    course.w.th_v = lambda x,z: (np.sin(x/17) + np.cos(z/65)).astype(np.float32)
    for n in (136,520):
        z,x = np.mgrid[:n,:n].astype(float) + .5 - n/2
        for dx,dz in ((0,0),(16,0),(16,-32),(-16,16),(0,0),(700,0),(.5,0)):
            cached = course.grid_flow(x+dx,z+dz,1.)
            np.testing.assert_array_equal(cached[:2],course.flow(x+dx,z+dz))
            np.testing.assert_array_equal(cached[2],course.w.th_v(x+dx,z+dz))
    assert len(course.flow_grids) == 2
    from scipy.ndimage import distance_transform_edt
    for wet in (np.zeros((16,16), bool), np.ones((16,16), bool), np.eye(16, dtype=bool),
                np.pad(np.ones((9,4), bool), ((0,3),(7,0)))):
        np.testing.assert_array_equal(river._bank_distance(wet), distance_transform_edt(wet).astype(np.float32))
    for cell in river.CELLS:
        here, _ = river.bed(course, (-256*cell, -256*cell), cell)
        assert here[256,256,0] > 0
        # The first pier is a solid obstacle on both grids.
        assert here[256+int(4/cell),256+int(30/cell),0] == 0


def drifting():
    world = World()
    flow = river.Course(world)
    world.course = flow
    assert len(flow.posts) == 3 and flow.flow(np.array([0.]), np.array([0.]))[0][0] > 1.
    water = NS(course=flow, pushers=[], probed=None)
    water.push = lambda *a, **k: water.pushers.append(a)
    life = riverlife.RiverLife(world, water)
    life.rng = random.Random(7)
    events = []
    sim = NS(mode="foot", client=False, bodies=[], events=[], clock=NS(hour=11.), peds=NS(list=[]), focus=lambda: (0., -30., 0., 0.),
             walker=NS(x=0., y=-30., vx=0., vy=0., wade=0., health=100), ev=lambda kind, **k: events.append((kind, k)))
    seen, dry, inside, most = set(), 0, 0, 0
    for frame in range(30 * 900):
        life.update(sim, 1 / 30)
        most = max(most, len(life.all))
        if frame % 30 == 0:
            at = np.array([(f.x, f.z) for f in life.all])
            seen |= {f.key for f in life.all}
            dry += int((~flow.wet(at[:, 0], at[:, 1])).sum())
            inside += sum(math.hypot(f.x - x, f.z - z) < r * .8 for f in life.all for x, z, r in PIERS)
            crew = [p for f in life.all for p, *_ in f.crew or ()]
            assert len(sim.peds.list) == len(crew)
            assert all(p.pose or p.gz > -6.6 for p in crew)
    print(f"drifting: {len(seen)} kinds in 15 minutes, at most {most} at once, {dry} on land, {inside} inside a pier, {len(events)} events")
    assert len(seen) > 40 and most <= riverlife.JUNK + riverlife.ODD + riverlife.SHOWS + riverlife.CAUGHT
    assert dry == 0 and inside == 0
    assert {"shout", "gsfx"} <= {k for k, _ in events}
    f = next(f for f in life.all if f.kind == "junk")          # a swimmer shoves things aside and moves the water
    f.held, f.x, f.z = 0., 0., 0.
    f.vx = f.vz = 0.
    sim.walker = NS(x=-.6, y=0., vx=2., vy=0., wade=1., health=100)
    sim.focus = lambda: (-.6, 0., 2., 0.)
    life.update(sim, 1 / 30)
    assert f.vx > .1 and any(p[4] == 2. or p[3] == 2. for p in water.pushers)
    sim.focus = lambda: (0., 390., 0., 0.)                     # gone from the river: everybody is taken off the map
    life.update(sim, 1 / 30)
    assert not life.all and not sim.peds.list
    print("swimmer and leaving: ok")


if __name__ == "__main__":
    models()
    scrolling()
    drifting()
