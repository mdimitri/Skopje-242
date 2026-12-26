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
        for w, h in ((18, 10), (12, 8), (9, 5), (6, 4), (4, 6)):
            f = mowing.Field((4000, -125, w, h, min(w, h) < 8))
            f.start(0)
            for i in range(6000):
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

    def test_shift(self):
        w = SimpleNamespace(chunk=120, lawns={(0, 0): (10, 20, 12, 8, False)})
        sim = SimpleNamespace(w=w, clock=SimpleNamespace(hour=23, dark=1), focus=lambda: (11, 21), mode="foot")
        shift = mowing.Shift()
        aud, say = Mock(), Mock()
        shift.update(sim, 0.04, aud, say, True)
        f = shift.visible[0]
        self.assertFalse(f.working)
        self.assertIsNone(shift.offer)
        sim.clock.hour, sim.clock.dark = 11, 0
        with patch.object(mowing.rl, "is_key_pressed", return_value=True):
            shift.update(sim, 0.04, aud, say, True)
        self.assertIs(f, shift.active)
        self.assertTrue(f.working)
        self.assertLess(f.todo.sum(), f.cut.size)
        say.assert_called_once()
        shift.active = None
        self.assertEqual(shift.growth(f).min(), 0)
        shift.now += mowing.GROW / 2
        self.assertAlmostEqual(shift.growth(f).min(), 0.5)
        shift.now += mowing.GROW
        self.assertTrue((shift.growth(f) == 1).all())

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
        self.assertTrue(mowing.sites(w, (0, 0), mask))
        for x, z, width, height, foot in mowing.sites(w, (0, 0), mask):
            self.assertTrue(foot)
            self.assertTrue(20 <= x < x + width <= 40 and 20 <= z < z + height <= 30)
            self.assertFalse(x <= 28 <= x + width and z <= 25 <= z + height)
        w.surf = bytes([3]) * 14400
        self.assertFalse(mowing.sites(w, (0, 0), mask))


def check_city():
    import pyray as rl
    import bake, grass, gl3d, world, yardground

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
    rl.unload_render_texture(rt)
    grass.close()
    rl.close_window()


if __name__ == "__main__":
    if "--city" in sys.argv:
        check_city()
    else:
        unittest.main()
