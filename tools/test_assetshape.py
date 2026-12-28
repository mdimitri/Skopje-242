"""What bodies meet in an Ultra model, read off its triangles (src/assetshape.py)."""
from pathlib import Path
import sys
import unittest

import numpy as np
import shapely as sh

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import assetshape  # noqa: E402


def box(x0, y0, z0, x1, y1, z1):
    p = np.array([[x, y, z] for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)], float)
    quads = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    return np.array([p[list(t)] for a, b, c, d in quads for t in ((a, b, c), (a, c, d))])


def height(tops, x, z):
    return max((h for x0, z0, x1, z1, h in tops if x0 <= x < x1 and z0 <= z < z1), default=None)


class Shape(unittest.TestCase):
    def test_stairs(self):
        steps = [box(k * .3, 0, 0, 6, .15 * (k + 1), 5) for k in range(10)]
        s = assetshape.shape(np.concatenate(steps))
        for k in range(9):
            self.assertAlmostEqual(height(s["tops"], k * .3 + .15, 2.5), .15 * (k + 1), delta=.19)
        self.assertAlmostEqual(height(s["tops"], 4, 2.5), 1.5, delta=.03)
        for x, z, r, lo, hi in s["posts"]:                  # nothing on the flight stops somebody who climbs it
            if .5 < x < 5 and 1 < z < 4:
                self.assertLessEqual(hi, .15 * min(10, x / .3 + 1) - .2)

    def test_fence(self):
        s = assetshape.shape(box(0, 0, 0, 8, 1., .1))
        x = np.array(s["posts"])
        self.assertTrue((np.diff(np.sort(x[:, 0])) < .7).all())     # no gap to walk through
        self.assertTrue((x[:, 4] > .7).all())
        self.assertEqual(s["props"], [])

    def test_loose(self):
        s = assetshape.shape(np.concatenate([box(0, 0, 0, 1.6, .5, .5), box(6, 0, 0, 6.15, 4, .15), box(10, 0, 0, 15, 3, 5)]))
        self.assertEqual(len(s["props"]), 2)                # a bench and a lamp, not the hut
        self.assertTrue(any(x > 9 for x, *_ in s["posts"]))

    def test_building(self):
        s = assetshape.shape(np.concatenate([box(0, 0, 0, 10, 12, 10), box(-.1, 0, 4, 0, 3, 6)]), sh.box(0, 0, 10, 10))
        self.assertEqual((s["posts"], s["props"]), ([], []))        # its walls stop people already


if __name__ == "__main__":
    unittest.main()
