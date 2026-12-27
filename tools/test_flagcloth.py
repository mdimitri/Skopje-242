"""The national flag: its drawing, where it flies, and the stiff flags of older worlds."""
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import flagcloth


class FlagTest(unittest.TestCase):
    def test_drawing(self):
        px = flagcloth.pixels(140)[:, :, :3].astype(int)                  # one pixel per unit of the official drawing
        self.assertEqual(px.shape, (140, 280, 3))
        self.assertGreater(min((px == px[::-1]).mean(), (px == px[:, ::-1]).mean()), .95)
        for (u, v), col in (((0, 0), flagcloth.GOLD), ((0, 22), flagcloth.RED), ((0, 60), flagcloth.GOLD), ((130, 0), flagcloth.GOLD),
                            ((22, 0), flagcloth.RED), ((120, 65), flagcloth.GOLD), ((70, 20), flagcloth.RED), ((40, 50), flagcloth.RED)):
            self.assertEqual(tuple(px[70 - v if v else 69, 140 + u if u < 140 else 139]), col, (u, v))

    def test_where_flags_fly(self):
        world = SimpleNamespace(flags=[(1., 2., 9., 1.6)], sites=[("school", 10., 20., 12.), ("pitch", 50., 50., 9.)], th=lambda x, z: 3.)
        yard = SimpleNamespace(gates=[(0., 0., 0., 6., 0., -1.)])
        flags = flagcloth.collect(world, [yard])
        self.assertEqual(flags.shape, (3, 4))
        np.testing.assert_allclose(flags[1], (10., 20., 9.9, 1.))
        np.testing.assert_allclose(flags[2], (7., 2.5, 10.4, 1.2))

    def test_baked_school_flag_goes(self):
        world = SimpleNamespace(sites=[("school", 10., 20., 12.)], th=lambda x, z: 3.)
        pos = np.array([(10.6, 9.4, 20.)] * 3 + [(10., 6., 20.)] * 3 + [(40., 9.4, 20.)] * 3, np.float32)
        col = np.array([(210, 30, 30, 255)] * 3 + [(120, 120, 120, 255)] * 3 + [(210, 30, 30, 255)] * 3, np.uint8)
        out = flagcloth.without_school_cloth(world, pos, col)
        self.assertTrue((out[:3] == 0).all())
        np.testing.assert_array_equal(out[3:], pos[3:])


if __name__ == "__main__":
    unittest.main()
