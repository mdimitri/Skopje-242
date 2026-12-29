"""Road markings should follow the actual rendered asphalt, even across a chunk edge."""
from pathlib import Path
import sys
import unittest
from unittest.mock import patch
from types import SimpleNamespace

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import roadwear


def area(tris):
    return np.cross(tris[:, 1]-tris[:, 0], tris[:, 2]-tris[:, 0])[:, 1]/2


class RoadPaint(unittest.TestCase):
    def test_ridge(self):
        # A long stripe crosses a 5 cm crown with a separate deck overhead.
        marks = np.array([[[0, .011, 0], [0, .011, 1], [2, .011, 0]]], np.float32)
        road = np.array([[[0,0,0], [0,0,1], [1,.05,0]],
                         [[1,.05,0], [0,0,1], [1,.05,1]],
                         [[1,.05,0], [1,.05,1], [2,0,0]]], np.float32)
        draped = roadwear._drape(marks, np.concatenate((road, road + [0,4,0]))).reshape(-1,3,3)
        self.assertAlmostEqual(area(draped).sum(), 1.)
        self.assertTrue((area(draped) > 0).all())
        for points in (draped.reshape(-1,3), draped.mean(1)):
            x, y, z = points.T
            np.testing.assert_allclose(y, .004 + .05*np.minimum(x, 2-x), atol=1e-6)

    def test_adjacent_chunk(self):
        p = np.array([[0,.011,0],[0,.011,1],[1,.011,0], [0,.16,0],[0,.16,1],[1,.16,0]], np.float32)
        c = np.repeat(np.array([[236,233,216,255],[181,175,161,255]], np.uint8), 3, 0)
        uv = np.zeros((6,2), np.float32)
        key = (120, 120)
        road = np.array([[0,0,0],[0,0,1],[1,0,0]], np.float32)
        w = SimpleNamespace(chunks={(121,120): {"m": {3: (0,3)}}},
                            mesh_arrays=lambda *_: (road, None, np.tile([57,61,66,255], (3,1))))
        with patch.object(roadwear, "_faces", {}):
            out, tex, colors = roadwear.markings(w, key, p, uv, c)
        np.testing.assert_allclose(out[colors[:,0]==236,1], .004)
        np.testing.assert_array_equal(out[colors[:,0]==181], p[3:])
        np.testing.assert_array_equal(p[:3,1], np.float32(.011))
        self.assertEqual(len(tex), len(out))


if __name__ == "__main__":
    unittest.main()
