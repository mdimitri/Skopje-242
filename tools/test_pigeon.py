"""The pigeon's walking and flying over a made-up roof, and its assets. Opens no window."""
import json
import math
import os
import random
import sys
import unittest
from types import SimpleNamespace

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.path.join(ROOT, "src")]
from sandboxes.activities.pigeon import bird, player   # noqa: E402

KEYS = ("fwd", "back", "left", "right", "up", "tap", "fast", "hover", "rollL", "rollR", "tumble", "spin", "free", "yaw", "pitch")
IDLE = dict.fromkeys(KEYS, 0)
A = bird.ASSETS
META = bird.Bird(0).meta


def make(floor=lambda x, z, y: 0., wall=lambda x, z, y: False, wet=lambda x, z, y: False):
    p = player.Player(META, floor, wall, wet, (1e6, 1e6))
    p.place(0, floor(0, 0, 1e9), 0, 0)
    return p


def run(p, seconds, **keys):
    out = []
    for i in range(int(seconds*60)):
        out.append(p.update(1/60, {**IDLE, **keys, "tap": int(i == 0 and keys.get("tap", 0))}))
    return out


class PigeonTest(unittest.TestCase):
    def test_assets(self):
        birds, hoods = (json.loads((A / f).read_text("utf8")) for f in ("birds.json", "hoods.json"))
        self.assertGreaterEqual(len(hoods), 30)
        for i in range(len(hoods)):
            self.assertTrue((A / "hoods" / f"{i:02d}.jpg").is_file(), i)
        for i, b in enumerate(birds):
            self.assertTrue((A / f"{i:02d}.npz").is_file() and (A / f"{i:02d}.jpg").is_file())
            self.assertGreater(len(set(b["names"])), 20)
        have = {f.stem.rstrip("0123456789") for f in (A / "sounds").glob("*.wav")}
        self.assertFalse({e["n"] for m in bird.MOVES for e in bird.SOUNDS.get(m, ())}-have)

    def test_a_tap_is_a_hop_and_a_hold_takes_off(self):
        p = make()
        run(p, .1, up=1, tap=1)
        run(p, 2.5)
        self.assertEqual(p.mode, "ground")
        run(p, 2, up=1, tap=1)
        self.assertEqual(p.mode, "air")
        run(p, 2, fwd=1)
        self.assertGreater(p.y, 60)

    def test_it_comes_down_and_stands(self):
        p = make()
        run(p, 3, up=1, tap=1)
        run(p, 3, fwd=1)
        run(p, 25, back=1)
        self.assertEqual(p.mode, "ground")
        self.assertAlmostEqual(p.y, 0, delta=1)

    def test_walks_and_leaves_a_roof_by_wing(self):
        p = make(lambda x, z, y: 1000. if x < 100 and y >= 1000-1e-6 else 0.)
        self.assertEqual(p.mode, "ground")
        run(p, 8, fwd=1)
        self.assertGreater(p.x, 100)
        run(p, 25, back=1)
        self.assertAlmostEqual(p.y, 0, delta=1)

    def test_never_inside_a_facade(self):
        def solid(x, z, y):
            return x > 800 and y < 3000
        rng = random.Random(1)
        for _ in range(12):
            p = make(lambda x, z, y: 3000. if x > 800 and y >= 3000 else 0., solid)
            run(p, 1.3, up=1, tap=1)
            for _ in range(14):
                for q in run(p, .5, **{k: rng.random() < .4 for k in ("left", "right", "fast", "back", "up")}, fwd=1, yaw=rng.uniform(-2, 2)):
                    self.assertFalse(solid(p.x, p.z, p.y+16))
                    self.assertTrue(np.isfinite([p.x, p.y, p.z]).all())

    def test_skeleton_stays_finite(self):
        rig = bird.Bird(0).rig
        p = make()
        rng = random.Random(2)
        for _ in range(40):
            for c in run(p, .2, **{k: int(rng.random() < .3) for k in KEYS[:12]}):
                pass
            self.assertTrue(np.isfinite(rig.pose(c)).all())

    def test_numpy_heights_do_not_crash_a_landing(self):
        p = make(lambda x, z, y: np.float32(3.))
        run(p, 2, up=1, tap=1)
        run(p, 25, back=1)
        self.assertEqual(p.mode, "ground")

    def test_restless_when_idle_and_open_eyed_in_the_air(self):
        p = make()
        p.rng.seed(4)
        turned, heard, played = set(), 0, set()
        for _ in range(60*60):
            p.update(1/60, dict(IDLE))
            turned.add(round(p.glance[0]/10))
            heard += len(p.heard)
            p.heard.clear()
            played |= {o[0] for o in p.over}
        self.assertGreater(len(turned), 6)
        self.assertGreater(heard, 5)
        self.assertIn("peck", played)
        self.assertGreater(len(played), 2)
        run(p, 2, up=1, tap=1)
        self.assertTrue(all(abs(c["blL"]) < .01 for c in run(p, 12, fwd=1)[60:]))

    def test_a_calm_bird_stays_calm(self):
        p = make()
        p.lively = 0.
        self.assertTrue(all(o == [0, 0, 0] for o in [p.update(1/60, dict(IDLE)) and p.glance for _ in range(1800)]))
        self.assertFalse(p.over or p.todo)

    def test_idle_never_walks_off_a_ledge(self):
        for seed in range(6):
            p = make(lambda x, z, y: 1000. if abs(x) < 25 and abs(z) < 25 and y >= 1000-1e-6 else 0.)
            p.rng.seed(seed)
            run(p, 60)
            self.assertAlmostEqual(p.y, 1000, delta=1)


class VisionTest(unittest.TestCase):
    def test_bent_picture_never_leaves_the_drawn_one(self):
        from sandboxes.activities.pigeon.vision import Vision
        v = Vision()
        px, py = np.meshgrid(np.linspace(-1, 1, 81), np.linspace(-1, 1, 81))
        for shape in ((16, 9), (4, 3), (21, 9)):
            for wide in (.6, .8, 1., 1.2, 1.4):
                for spread, v.option in ((s, o) for s in np.linspace(0, 1, 11) for o in (0, 1)):
                    v.update(0, 0, *shape, False, wide, spread)
                    a, c, w, _ = v.spread
                    side, edge, up, down = v.reach
                    turn = px*(a+(1-a)*px**2)
                    self.assertTrue((np.diff(turn, axis=1) > 0).all())
                    q = np.abs(px)*2-1
                    r = q*q+py*py*.7
                    if v.option:
                        yaw, pitch = np.sign(px)*side*(c+w*q*(.86+.14*r)), edge*py*(.88+.12*r)
                    else:
                        yaw, pitch = side*turn, (edge+(np.where(py < 0, down, up)-edge)*(1-px**2))*py
                    x, y = np.abs(np.tan(yaw)/v.lens[0]).max(), np.abs(np.tan(pitch)/(np.cos(yaw)*v.lens[1])).max()
                    self.assertLess(max(x, y), 1.03, (shape, wide, spread, v.option, x, y))


class DetailTest(unittest.TestCase):
    def test_simpler_shapes_sooner(self):
        import pyray as rl
        from bake import Streamer
        from render import Frustum
        height = rl.get_render_height
        rl.get_render_height = lambda: 900
        try:
            cam = rl.Camera3D((0, 2, 0), (1, 2, 0), (0, 1, 0), 86, 0)
            full = Frustum(cam, 16/9, 850).lod_fpx
            Frustum.lod_k = .7
            self.assertAlmostEqual(Frustum(cam, 16/9, 850).lod_fpx, full*.7)
            self.assertAlmostEqual(Frustum(cam, 16/9, 850).fpx, full)
        finally:
            Frustum.lod_k, rl.get_render_height = 1., height
        st = SimpleNamespace(world=SimpleNamespace(chunk=50.), focus=(25., 25.), eye_height=0., tree_k=1.)
        want = [Streamer._tree_want(st, (i, 0), False) for i in range(1, 9)]
        st.tree_k = .7
        soon = [Streamer._tree_want(st, (i, 0), False) for i in range(1, 9)]
        self.assertTrue(all(a >= b for a, b in zip(want, soon)) and want != soon and want[0] == soon[0])


class CityTest(unittest.TestCase):
    """The bird among vehicles, trees, posts and people of a flat made-up city."""
    def roam(self, cars=(), people=(), points=(), trees=None):
        import vehicles
        from sandboxes.activities.pigeon import game, solids
        self.V = vehicles
        world = SimpleNamespace(ground_y=lambda x, z: np.float64(0.), th=lambda x, z: 0., broken_ver=0, points_near=lambda x, z, r: list(points),
                                has_tree=lambda x, z: trees is not None, tree_info=lambda x, z: trees, wet=lambda x, z, y: False)
        self.sim = SimpleNamespace(traffic=SimpleNamespace(cars=list(cars)), bodies=[], trains=SimpleNamespace(trains=[]), peds=SimpleNamespace(list=list(people)))
        r = object.__new__(game.Roam)
        r.city = SimpleNamespace(floor=lambda x, z, y: np.float64(0.), wall=lambda x, z, y: False)
        r.solids, r.k, r.ride, r.was, r.play = solids.Solids(world), 1/100, None, "ground", lambda *a: None

        def magnet(x, z, y):
            m = r.solids.magnet(x/100, z/100, y/100)
            return m and (m[0]*100, m[1]*100)
        r.p = player.Player(META, lambda x, z, y: r.floor(x/100, z/100, y/100)[0]*100, lambda x, z, y: r.wall(x/100, z/100, y/100+.16), magnet=magnet)
        return r

    def run_(self, r, seconds, each=lambda: None, **keys):
        for i in range(int(seconds*60)):
            r.p.update(1/60, {**IDLE, **keys})
            each()
            r.solids.update(self.sim, r.p.x/100, r.p.z/100)
            r.carry(1/60)

    def car(self, name, **k):
        import vehicles
        return SimpleNamespace(**{**dict(kind=vehicles.IDS.index(name), x=0., y=0., h=0., gz=0., pitch=0., roll=0., v=0., trh=None, tgz=None, tpitch=None, troll=None), **k})

    def drop(self, r, x, z, y):
        r.p.place(x*100, y*100, z*100, 0)
        r.solids.update(self.sim, x, z)
        r.p.mode, r.p.airT, r.p.v = "air", 9, 80
        self.run_(r, 9, back=1)

    def test_every_vehicle_and_tree_has_a_height_map(self):
        import treegen
        import vehicles
        from sandboxes.activities.pigeon import solids
        self.assertFalse([n for n in vehicles.IDS if not solids.shape("car"+n)])
        self.assertFalse([s for s, _ in treegen.URBAN+treegen.FOREST for v in range(treegen.VARIANTS) if not solids.shape(f"crown{s}{v}")])

    def test_lands_on_a_bus_and_rides_along(self):
        bus = self.car("Gradski Avtobus", x=.5, h=.3)
        r = self.roam([bus])
        self.drop(r, 0, 0, 6)
        self.assertEqual(r.p.mode, "ground")
        self.assertAlmostEqual(r.p.y/100, 3.1, delta=.15)
        r.p.fidget = lambda *a: None
        a = r.solids.again(r.ride).local(r.p.x/100, r.p.z/100)

        def drive():
            bus.h += .3/60
            bus.x, bus.y = bus.x+math.cos(bus.h)*12/60, bus.y+math.sin(bus.h)*12/60
        self.run_(r, 5, drive)
        self.assertGreater(math.hypot(bus.x, bus.y), 20)
        b = r.solids.again(r.ride).local(r.p.x/100, r.p.z/100)
        self.assertLess(math.dist(a, b), .02)

    def test_a_bus_is_solid(self):
        r = self.roam([self.car("Gradski Avtobus", h=math.pi/2)])
        r.p.place(-600, 120, 0, 0)
        r.p.mode, r.p.airT, r.p.v = "air", 9, 900
        r.solids.update(self.sim, -6, 0)
        for _ in range(180):
            self.run_(r, 1/60, fwd=1)
            if r.p.y < 250:
                self.assertLess(r.p.x, -90)

    def test_a_car_does_not_drive_through_the_bird(self):
        car = self.car("Zastava Yugo", x=-8., v=9.)
        r = self.roam([car])
        r.p.place(0, 0, 0, 0)

        def drive():
            car.x += 9/60
        for _ in range(100):
            self.run_(r, 1/60, drive)
            self.assertIsNone(r.solids.hit(r.p.x/100, r.p.z/100, r.p.y/100+.08))
        self.assertGreater(r.p.y+abs(r.p.z), 30)

    def test_lands_on_a_lamp_a_tree_and_a_head(self):
        r = self.roam(points=[(.2, .1, .22, -1., 6.5)])
        self.drop(r, 0, 0, 8)
        self.assertEqual((r.p.mode, round(r.p.y/100, 1)), ("ground", 6.5))
        self.assertLess(math.hypot(r.p.x-20, r.p.z-10), 23)
        r = self.roam(points=[(0., 0., .5, -1., 9.)], trees=(3., 0))
        self.drop(r, 1, 1, 22)
        self.assertEqual(r.p.mode, "ground")
        self.assertGreater(r.p.y, 200)
        who = SimpleNamespace(mode="walk", x=.1, y=0., h=0., gz=0., hy=0., arch=1, v=1.3)
        r = self.roam(people=[who])
        self.drop(r, 0, 0, 3)
        self.assertGreater(r.p.y, 130)

        def walk():
            who.x += 1.3/60
        self.run_(r, 3, walk)
        self.assertGreater(r.p.y, 130)
        self.assertLess(abs(r.p.x/100-who.x), .2)


if __name__ == "__main__":
    unittest.main()
