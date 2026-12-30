"""Run from the game root. The optional city check needs a built world and GL."""

import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import mowing


class LawnTests(unittest.TestCase):
    def test_routes(self):
        for w, h in ((24, 14), (14, 24), (18, 10), (12, 8), (14, 7), (9, 5), (6, 4), (4, 6)):
            f = mowing.Field((4000, -125, w, h, min(w, h) < 8))
            f.start(0)
            for i in range(9600):
                f.move(1 / 60, i / 60)
                if f.rest:
                    break
            self.assertTrue(f.rest)
            self.assertTrue(f.progress())
            self.assertGreater(f.score, 0.96)
            self.assertLess(i / 60, f.left)
            self.assertEqual(len(f.route), 2 * mowing.math.ceil(min(w, h) / (1.3 if f.foot else 1.65)))

    def test_swipe(self):
        f = mowing.Field((10, 20, 9, 5, True))
        f.p, f.q = 14, 22
        f.start(1234.56789)
        f.move(0.04, f.started, (1, 0, 0))
        self.assertFalse(f.progress())
        self.assertEqual(f.score, 0)
        f.move(0.04, f.started, (0, 0, 180))
        f.move(0.04, f.started, (0, 0, -300))
        f.progress()
        self.assertGreater(f.score, 0)
        self.assertTrue((f.cut[:, 10] == f.started).sum() >= 3)
        f.start(1240)
        self.assertFalse(f.progress())
        self.assertEqual(f.score, 0)

    def test_payout_and_expiry(self):
        for won in (True, False):
            f = mowing.Field((0, 0, 12, 8, False))
            f.start(59.77)
            if won:
                f.cut[:] = f.started
            _, payout = f.play(f.left, (0, 0, 0))
            self.assertEqual(payout, f.reward if won else 0)
            self.assertTrue(f.finished)
            self.assertEqual(f.play(0.05, (1, 0, 0))[1], 0)

    def test_late_takeover_restores_work(self):
        for width, height in ((24, 14), (9, 5)):
            f = mowing.Field((10, 20, width, height, width < 10))
            f.cut[:] = 99
            f.cut[-1] = 100
            f.start(100)
            self.assertEqual(f.todo.sum(), mowing.math.ceil(.9*f.cut.size))
            self.assertTrue((f.cut[f.todo] == 100-mowing.GROW).all())
            self.assertFalse(f.todo[-1].any())
            self.assertFalse(f.progress())
            self.assertEqual(f.score, 0)

    def test_large_lawn_uniforms(self):
        import grass
        for size in (24*14*4, 9*5*4):
            samples = np.linspace(0, 1, size, dtype=np.float32)
            packed = grass.lawn_ages(samples)
            self.assertTrue(packed.flags.c_contiguous)
            self.assertEqual(packed.dtype, np.float32)
            self.assertLessEqual(len(packed), 180)
            index = np.arange(size)
            decoded = (packed.ravel().astype(int)[index//2] >> ((index % 2)*8)) & 255
            np.testing.assert_allclose(decoded / 255, samples, atol=.002)

    def test_shift(self):
        w = SimpleNamespace(chunk=120, lawns={(0, 0): (10, 20, 12, 8, False)}, ground_y=lambda x, z: 0)
        sim = SimpleNamespace(w=w, clock=SimpleNamespace(day=0, hour=23, dark=1), focus=lambda: (11, 21), mode="foot")
        shift = mowing.Shift()
        aud, say = Mock(), Mock()
        shift.update(sim, 0.04, aud, say, True)
        f = shift.visible[0]
        self.assertFalse(f.working)
        self.assertIsNone(shift.offer)
        sim.clock.hour, sim.clock.dark = 11, 0
        shift.update(sim, 0.04, aud, say, True)
        sim.walker = SimpleNamespace(x=11, y=21, h=0)
        shift.take_over(sim)
        self.assertIs(f, shift.active)
        self.assertEqual(f.state, "watch")
        self.assertLess(f.todo.sum(), f.cut.size)
        say.assert_called_once()
        shift.active = None
        self.assertEqual(shift.growth(f).min(), 0)
        shift.now += mowing.GROW / 2
        self.assertAlmostEqual(shift.growth(f).min(), 0.5)
        shift.now += mowing.GROW
        self.assertTrue((shift.growth(f) == 1).all())

    def test_exit_presents_and_consumes_key(self):
        for foot in (False, True):
            for key, result in ((mowing.rl.KEY_ESCAPE, ""), (mowing.rl.KEY_ENTER, "done"), (mowing.rl.KEY_F, "done")):
                w = SimpleNamespace(ground_y=lambda x, z: 0, edges_near=lambda *a: [])
                sim = SimpleNamespace(w=w, walker=SimpleNamespace(x=10, y=21, h=0))
                shift = mowing.Shift()
                shift.offer = mowing.Field((10, 20, 9, 5, foot))
                shift.take_over(sim)
                shifted = shift.active
                shift.entry = shift.duration
                shift.result = result
                present, aud = Mock(), Mock()
                with patch.object(mowing, "rl") as rl, patch.object(shift, "hud"):
                    rl.KEY_ESCAPE, rl.KEY_ENTER, rl.KEY_F = 256, 257, 70
                    rl.CAMERA_PERSPECTIVE = 0
                    rl.is_key_pressed.side_effect = lambda k: k == key and not rl.end_drawing.called
                    rl.get_mouse_delta.return_value.x = 0
                    for _ in range(25):
                        shift.frame(sim, Mock(), None, present, aud, Mock(), 800, 600, .05, 0)
                        if not shift.active:
                            break
                    self.assertIsNone(shift.active)
                    self.assertGreater(rl.end_drawing.call_count, 0)
                    self.assertEqual(present.end.call_count, rl.end_drawing.call_count)
                    self.assertFalse(rl.is_key_pressed(key))
                    self.assertIsNone(shift.offer)
                    self.assertEqual(sim.walker.vx, 0)
                    self.assertEqual((sim.walker.x, sim.walker.y), shift.beside(shifted))

    def test_win_dismounts_without_input(self):
        for foot in (False, True):
            w = SimpleNamespace(ground_y=lambda x, z: 0, edges_near=lambda *a: [])
            sim = SimpleNamespace(w=w, walker=SimpleNamespace(x=10, y=21, h=0), money=0)
            shift = mowing.Shift()
            f = shift.offer = mowing.Field((10, 20, 9, 5, foot))
            shift.take_over(sim)
            shift.entry = shift.duration
            f.cut[:] = f.started
            with patch.object(mowing, "rl") as rl, patch.object(shift, "hud"):
                rl.is_key_pressed.return_value = rl.is_key_down.return_value = False
                rl.get_mouse_delta.return_value.x = 0
                for i in range(20):
                    shift.frame(sim, Mock(), None, Mock(), Mock(), Mock(), 800, 600, .05, i*.05)
                    if not shift.active:
                        break
            self.assertIsNone(shift.active)
            self.assertEqual(sim.money, f.reward)
            self.assertEqual(f.state, "out")

    def test_mower_inertia(self):
        f = mowing.Field((0, 0, 24, 14, False))
        f.debris = []
        for _ in range(50):
            f.move(.02, 0, (1, 1, 0))
        self.assertTrue(.5 < f.yaw < 1.4)
        speed, yaw = f.speed, f.yaw
        for _ in range(10):
            f.move(.02, 0, (0, 0, 0))
        self.assertTrue(speed * .5 < f.speed < speed)
        self.assertGreater(f.yaw, yaw)

    def test_two_passes_and_next_day(self):
        from clock import GameClock

        for width, height in ((24, 14), (7, 14)):
            w = SimpleNamespace(ground_y=lambda x, z: 0, chunk=120,
                                lawns={(0, 0): (10, 20, width, height, width < 8)})
            sim = SimpleNamespace(w=w, clock=GameClock(7), focus=lambda: (15, 23), mode="foot")
            shift, aud = mowing.Shift(), Mock()
            aud.loop = lambda *a, **k: None
            states = []
            for _ in range(6600):
                sim.clock.update(.1)
                shift.update(sim, .1, aud, None, False)
                f = shift.visible[0]
                if not states or states[-1] != f.state:
                    states.append(f.state)
                    if f.state == "rest":
                        self.assertEqual(f.worker, f.bench)
                    if f.state == "back":
                        self.assertEqual(shift.growth(f).min(), 1)
            self.assertEqual(states, ["work", "out", "rest", "back", "work", "out", "rest", "leave", "gone"])
            self.assertEqual(sum(call.args[0] == "beer_open" for call in aud.play.call_args_list), 2)
            self.assertEqual(f.passes, 2)
            sim.clock.shift(13)
            shift.update(sim, .1, aud, None, False)
            self.assertTrue(shift.visible[0].working)
            self.assertEqual(shift.visible[0].passes, 0)

    def test_blade_contact_and_suspension(self):
        w = SimpleNamespace(ground_y=lambda x, z: .06*x - .03*z)
        for foot in (False, True):
            f = mowing.Field((10, 20, 9, 5, foot))
            x, z = f.head() if foot else (f.p, f.q)
            f.debris = [(x, z-.1, 1), (x, z-.1, 2)]
            f.move(.04, 1, (0, 0, 5))
            self.assertFalse(f.debris)
            self.assertEqual({k for *_, k, t in f.flying}, {0, 1, 2})
            f.animate(w, .04, True)
            self.assertGreater(f.motor, 0)
            if not foot:
                self.assertGreater(f.bounce, 0)
                self.assertGreater(f.pitch, 0)
                self.assertLess(f.roll, 0)
            f.animate(w, 1, False)
            f.stamp(x, z, .45, 1)
            self.assertFalse(f.flying)

    def test_crew_skins(self):
        import mowart

        for foot in (False, True):
            arrays, grip = mowart.body(foot, 3, -4, None)
            other, _ = mowart.body(foot, 3, 4, None)
            self.assertGreater(len(arrays[0]), 6000)
            self.assertTrue(np.isfinite(arrays[0]).all())
            self.assertFalse(np.allclose(arrays[0], other[0]))
            self.assertGreater(grip[0][1], 0.5)

    def test_no_paving(self):
        w = SimpleNamespace(
            chunk=120,
            margin=4,
            hx=120,
            hy=120,
            ncx=120,
            ncy=120,
            cell=2,
            surf=bytes(14400),
            road_surface_tiles=None,
            hilly=False,
            chunks={},
            points_near=lambda *a: [(28, 25, 1, 0, 4)],
        )
        mask = np.zeros((256, 256), bool)
        mask[48:68, 48:88] = True
        reference = mowing.sites(w, (0, 0), mask)
        self.assertTrue(reference)
        # Shared obstacle cells and clipped corners must not double-clear a strip.
        w.points_near = lambda *a: [(28,25,1)]*300 + [(-1,-1,.3),(122,119,.75),(5,130,1.)]
        self.assertEqual(mowing.sites(w, (0, 0), mask), reference)
        for x, z, width, height, foot in mowing.sites(w, (0, 0), mask):
            self.assertTrue(foot)
            self.assertTrue(20 <= x < x + width <= 40 and 20 <= z < z + height <= 30)
            self.assertFalse(x <= 28 <= x + width and z <= 25 <= z + height)
        w.surf = bytes([3]) * 14400
        self.assertFalse(mowing.sites(w, (0, 0), mask))


def check_city():
    import pyray as rl
    import bake, grass, gl3d, world, yardground, present, font

    rl.set_config_flags(rl.FLAG_WINDOW_HIDDEN)
    rl.init_window(512, 512, "Lawn check")
    w = world.World("data/cache/world", navigation=False)
    data = yardground.load(w)
    if data:
        yardground.apply(w, data)
    w.lawns = {}
    rt = rl.load_render_texture(512, 512)
    for key in mowing.NOVO:
        bake.bake_chunk(w, *key, rt)
        model = grass.build_chunk(w, key, rt, 1)
        assert model is not None
        gl3d.free_model(model)
        assert w.lawns.get(key), key
        print(key, w.lawns[key])
    assert len(set(w.lawns.values())) == 6
    font.load()
    screen = present.Present()
    shift = mowing.Shift()
    sim = SimpleNamespace(w=w, lik=0, money=0)

    def draw(cam, *args):
        rl.begin_mode_3d(cam)
        grass.draw(cam, None, w, 0, detail=0, shift=shift)
        shift.draw(sim)
        rl.end_mode_3d()

    renderer = SimpleNamespace(draw=draw, prepare_far=lambda *args: None)
    aud, say = Mock(), Mock()
    for foot in (False, True):
        for action in ("cancel", "win", "expire"):
            f = mowing.Field(max((site for site in w.lawns.values() if site[4] == foot), key=lambda s: s[2]*s[3]))
            shift.visible, shift.offer = [f], f
            sim.walker = SimpleNamespace(x=f.p, y=f.q+1, h=0)
            shift.take_over(sim)
            for frame in range(50):
                if frame == 28 and action == "win":
                    f.cut[:] = f.started
                if frame == 28 and action == "expire":
                    f.left = .01
                key = rl.KEY_ESCAPE if action == "cancel" else rl.KEY_ENTER
                with patch.object(rl, "is_key_pressed", side_effect=lambda k: action != "win" and k == key and frame == 30):
                    screen.activate(512, 512)
                    shift.frame(sim, renderer, None, screen, aud, say, 512, 512, .05, 0)
                if not shift.active:
                    break
            assert not shift.active and f.state == ("out" if action == "win" else "back")
            assert shift.grass.get(f) and gl3d._object_shader
            assert bool(shift.result) == (action != "cancel")
            f.walk(30, shift.now)
            assert f.state == ("rest" if action == "win" else "work")
            print("trimmer" if foot else "mower", action, "released on frame", frame)
    shift.close()
    rl.unload_render_texture(rt)
    grass.close()
    rl.close_window()


if __name__ == "__main__":
    if "--city" in sys.argv:
        check_city()
    else:
        unittest.main()
