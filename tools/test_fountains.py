"""The moving water of the Ultra fountains: every jet lands where its model wants it, and the mesh carries it unchanged."""
import json
import sys
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "tools")]
import fountains  # noqa: E402


class Jets(unittest.TestCase):
    def test_landing(self):
        from types import SimpleNamespace
        import centar_monuments as cm
        m = SimpleNamespace(jets=[])
        for a, b, rise in (((0, 1, 0), (4, 1, 0), 3.), ((0, 12, 0), (.1, 1, 0), 0.), ((5, 2, 5), (5, 2, 5), 2.)):
            cm.jet(m, a, b, rise)
            x, y, z, vx, vy, vz, t = m.jets[-1][:7]
            np.testing.assert_allclose((x + vx*t, y + vy*t - 4.905*t*t, z + vz*t), b, atol=.03)

    def test_mesh(self):
        jets = np.array([(1, 2, 3, 0, 6, 0, 1.2, .04, 0), (1, 2, 3, 0, .3, 0, 1.6, .5, 2)], float)
        pos, vel, uv, col = fountains._mesh(jets, np.random.default_rng(1))
        self.assertEqual(len(pos) % 6, 0)
        np.testing.assert_allclose(sorted(set(np.abs(uv[:, 1]).round(3))), (1.2, 1.6))
        self.assertEqual(set(col[:, 2].tolist()), {0, 2})

    def test_hue(self):
        for t in np.linspace(0, 200, 400):
            self.assertLess(max(abs(a - b) for a, b in zip(fountains.hue(t), fountains.hue(t + .1))), .05)


if __name__ == "__main__":
    unittest.main()
