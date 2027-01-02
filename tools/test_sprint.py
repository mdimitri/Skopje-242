"""Sprint 242 regression. Run from root. --render drives the sandbox in a hidden window."""
import json
from pathlib import Path
import sys
from types import SimpleNamespace as NS
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/"src"), str(ROOT)]
from sandboxes.activities.ajvar import shelf
from sandboxes.activities.sprint.hill import Ride, grade, rise, road
from sandboxes.activities.sprint.race import Car, Race, RIVALS, TRUCKS, opponents, DISTANCE, HZ, LIMIT


def run(rival, fps=60, gas=-.6, change=6300, boost=2):
    a = Race(rival)
    p = a.player
    while not a.done:
        a.advance(1/fps, a.time>=gas, p.rpm>=change and p.speed>=8, p.gear>=boost)
    return a


class Sprint(unittest.TestCase):
    def test_climb(self):
        self.assertAlmostEqual(rise(DISTANCE), 25.54, delta=.1)
        for i in range(DISTANCE*4):
            x = i/4
            self.assertTrue(.068 <= grade(x) <= .132)
            self.assertEqual(road(x, 3), road(x, -3))
        self.assertGreater(abs(road(9, 3)-road(9, 1)), .07)
        coast = []
        for x in (38, 113):
            truck = Car(kind=95, x=x, gear=4, speed=15)
            truck.drive(0, False, 1.)
            coast.append(truck.speed)
        self.assertLess(coast[0], coast[1])

    def test_ride_and_exhaust(self):
        for kind in TRUCKS:
            ride = Ride(kind, 2)
            for step in range(HZ):
                ride.step(1/HZ, 9+ride.front, 0, 3, 1.)
            self.assertGreater(abs(ride.roll.value), .003)
            twist = ride.twist.value
            for step in range(HZ):
                ride.step(1/HZ, 9+ride.front, 0, 6, 1.)
            self.assertGreater(ride.twist.value, twist*1.9)
            self.assertGreater(len(ride.smoke), 200)
            for t, x, y, z, side, speed, fuel in ride.smoke:
                self.assertLess(0, 9+ride.front-x)
                self.assertLess(9+ride.front-x, 4)
                self.assertGreater(y-road(x, z), 3.)
                self.assertGreater(side*(z-2), .75)
            for step in range(3*HZ):
                ride.step(1/HZ, 24., 0, 0, 0.)
            self.assertAlmostEqual(ride.twist.value, 0., places=6)
            self.assertFalse(ride.smoke)

    def test_old_truck_record(self):
        data = {"sprint":{"95/96":dict(ms=12345, won=True)}}
        race = Race(opponents(95)[0], 95)
        self.assertEqual(race.key, "hill/95/96")
        while not race.done:
            race.advance(1/60, race.time>=-.55, race.player.rpm>=2340)
        self.assertTrue(race.record(data))
        self.assertEqual(data["sprint"]["95/96"]["ms"], 12345)
        self.assertEqual(Race(RIVALS[0]).key, "0/5")

    def test_heavy_fleet(self):
        data = {}
        for kind in TRUCKS:
            rivals = opponents(kind)
            self.assertEqual({r.kind for r in rivals}, set(TRUCKS)-{kind})
            for rival in rivals:
                for fps in (20, 60, 144):
                    a = Race(rival, kind)
                    p = a.player
                    while not a.done:
                        a.advance(1/fps, a.time>=-.55, p.rpm>=2340, p.charged)
                    self.assertTrue(a.won, (kind, rival.kind, fps, p.finish, a.other.finish))
                    self.assertTrue(p.used)
                    self.assertEqual((p.clean,p.gear), (5,6))
                    a.record(data)
        self.assertEqual(len(data["sprint"]), 12)

    def test_boost_recovery(self):
        p = Car(kind=95, rpm=1900, speed=4)
        self.assertEqual(p.shift(), "early")
        for n in (1, 2):
            p.cut, p.rpm = 0., 2300
            self.assertEqual(p.shift(), "clean")
            self.assertFalse(p.fire())
            p.cut = 0.
            self.assertEqual(p.fire(), n==2)
        self.assertFalse(p.fire())

    def test_timing(self):
        for r in RIVALS:
            for fps in (20, 30, 60, 144):
                a = run(r, fps)
                self.assertEqual(a.player.clean, 4)
                self.assertTrue(a.won, (fps, r.name, a.player.finish))
                self.assertAlmostEqual(a.photo[0], DISTANCE)
                self.assertLess(a.photo[1], DISTANCE)
                self.assertAlmostEqual(a.other.finish, run(r).other.finish)
        self.assertFalse(run(RIVALS[2], boost=6).won)
        self.assertFalse(run(RIVALS[2], change=5200).won)

    def test_lights_and_limiter(self):
        a = Race(RIVALS[0])
        a.advance(3, True, True, True)
        p = a.player
        self.assertEqual((p.launch, p.gear, p.used, p.x), ("spin", 1, False, 0))
        a.advance(4, True)
        self.assertEqual(p.speed, 12)
        self.assertEqual(p.shift(), "late")
        self.assertFalse(p.fire())
        self.assertIsNone(p.shift())
        a.advance(.6, True)
        self.assertTrue(p.fire())
        a.advance(2, True)
        self.assertFalse(p.fire())
        a.advance(20, True)
        self.assertTrue(a.done and p.finish)
        self.assertLess(a.photo[0], DISTANCE)
        self.assertEqual(run(RIVALS[1], gas=0).player.launch, "slow")

    def test_finish_same_tick(self):
        a = Race(RIVALS[2])
        a.tick = 10*HZ
        a.player = Car(x=DISTANCE-.13, gear=5, speed=40)
        a.other = Car(x=DISTANCE-.11, gear=5, speed=40, used=True)
        a.advance(.05, True)
        self.assertTrue(a.done and not a.won)
        self.assertAlmostEqual(a.photo[1], DISTANCE)
        self.assertAlmostEqual(a.photo[0], DISTANCE-.02)
        before = a.player.finish
        a.advance(5, True)
        self.assertEqual(a.player.finish, before)

    def test_no_finish_no_record(self):
        a = Race(RIVALS[0])
        data = {}
        self.assertFalse(a.record(data))
        a.advance(LIMIT+4, False)
        self.assertEqual(a.tick, LIMIT*HZ)
        self.assertTrue(a.done and not a.won)
        self.assertFalse(a.record(data))
        self.assertEqual(data, {})

    def test_save_and_rematch(self):
        data = {"jars": [], "made": 3}
        for rival in RIVALS:
            win = run(rival)
            self.assertTrue(win.record(data))
            saved = json.loads(json.dumps(shelf.snapshot(data)))
            self.assertFalse(run(rival, change=8000).record(saved))
            self.assertEqual(data, saved)
        self.assertEqual(len(data["sprint"]), 3)
        self.assertEqual(data["made"], 3)

    def test_entry(self):
        from sandboxes.runtime import sites
        w = NS(wash_bays={"a":(2., 4., 1.57)}, ground_y=lambda x,z:3.)
        p = NS(x=2., y=4., az=3., z=0.)
        sim = NS(w=w, walker=p, wanted=None, mode="foot")
        with patch.object(sites, "water_view", return_value=None):
            self.assertEqual(sites.offer(sim, 0), ("sprint", "a"))
            p.x = 5.
            self.assertIsNone(sites.offer(sim, 0))
            p.x, p.az = 2., 7.
            self.assertIsNone(sites.offer(sim, 0))
            p.az, sim.wanted = 3., NS(level=1)
            self.assertIsNone(sites.offer(sim, 0))


def render():
    import pyray as rl
    import font
    from sandboxes.runtime import manager
    from sandboxes.activities.sprint.game import Scene
    rl.set_config_flags(rl.FLAG_WINDOW_HIDDEN)
    rl.init_window(1280, 720, "Sprint")
    font.load()
    s = Scene(None, {}, "", 242)
    s.prepare(0)
    assert s.strip.shader.id != rl.rl_get_shader_id_default()
    keys = set()

    def frame(*pressed):
        keys.clear()
        keys.update(pressed)
        rl.begin_drawing()
        ui = manager.Canvas()
        rl.begin_mode_2d(ui.camera)
        result = s.frame(ui, 1/30)
        rl.end_mode_2d()
        rl.end_drawing()
        return result

    try:
        with patch.object(rl, "is_key_pressed", side_effect=lambda k:k in keys), \
             patch.object(rl, "is_key_down", side_effect=lambda k:k in keys):
            assert frame() and frame(rl.KEY_ENTER)
            tick = s.race.tick
            assert frame(rl.KEY_H) and frame() and s.race.tick==tick
            assert frame(rl.KEY_H) and frame(rl.KEY_ESCAPE)=="pause"
            s.back()
            assert not s.data
            for i in range(3):
                if i:
                    frame(rl.KEY_D, rl.KEY_C, rl.KEY_L, rl.KEY_O)
                frame(rl.KEY_ENTER)
                a = s.race
                while not a.done:
                    p = a.player
                    inputs = [rl.KEY_W] if a.time>=-.6 else []
                    if p.rpm>=6300 and p.speed>=8:
                        inputs.append(rl.KEY_SPACE)
                    if p.gear>=2 and not p.used:
                        inputs.append(rl.KEY_LEFT_SHIFT)
                    assert frame(*inputs)
                assert a.won and s.best and frame()
            assert len(s.data["sprint"])==3
            for kind in TRUCKS:
                frame(rl.KEY_E)
                assert s.kind==kind
                frame(rl.KEY_B)
                assert s.answer>0
                frame(rl.KEY_ENTER)
                a = s.race
                while not a.done:
                    p = a.player
                    inputs = [rl.KEY_W] if a.time>=-.55 else []
                    if p.rpm>=2340:
                        inputs.append(rl.KEY_SPACE)
                    if p.charged and not p.used:
                        inputs.append(rl.KEY_LEFT_SHIFT)
                    if a.tick in (240,960):
                        inputs.append(rl.KEY_C)
                    assert frame(*inputs)
                assert a.won and s.best
            assert len(s.data["sprint"])==7
            assert not frame(rl.KEY_ESCAPE)
    finally:
        s.close()
        rl.close_window()


if __name__=="__main__":
    if "--render" in sys.argv:
        render()
    unittest.main(argv=sys.argv[:1])
