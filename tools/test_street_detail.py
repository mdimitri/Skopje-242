"""Regression checks for the live vehicle, window and street detail paths."""
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import bake
import carmesh
import escapes
import firestairs
import gl3d
import lightmap
import render
import vehicles


class StreetDetail(unittest.TestCase):
    def test_rims_face_outward(self):
        for kind in (0, vehicles.IDS.index("Zastava Koral"), vehicles.BUS):
            with patch.object(gl3d, "_mesh_wheel", side_effect=lambda _, wheels: wheels[0]):
                x, y, track, (_, p, c) = gl3d.front_wheel(kind)
            self.assertGreater(c[p[:, 2] > 0, :3].max(), 100)
            for z in (-track, track):
                m = np.reshape(render._wheel_mat(render.rl.matrix_identity(), 1.2, .4, x, y, z), (4, 4))
                self.assertGreater(m[2, 2] * z, 0)
                self.assertAlmostEqual(np.linalg.det(m), 1)

    def test_cabin(self):
        for kind in (2, vehicles.BUS, vehicles.ARTIC_BUS, vehicles.IDS.index("JSP Dvokatnik")):
            seats, _, _ = gl3d._passenger_seats(kind, carmesh.ultra())
            self.assertGreater(len(seats), 0)
            self.assertLess(np.abs(seats[:, 2]).max(), vehicles.DIMS[kind][1] / 2)
            p, uv, rgba = gl3d.car_arrays(kind, 0, steer_wheels=True)
            glass = uv[:, 0] == 2
            self.assertTrue(glass.any() and glass[np.argmax(glass):].all())
            self.assertLessEqual(rgba[glass, :3].max(), 127)

    def test_night(self):
        lit = lightmap.window_fraction
        self.assertGreater(lit(21), lit(0))
        self.assertGreater(lit(0), lit(3))
        self.assertGreater(lit(6), lit(3))
        self.assertAlmostEqual(lit(24), lit(0))

    def test_raised_medians_only(self):
        p = np.zeros((12, 3), np.float32)
        p[:, 1] = np.repeat([.06, .205, .215, .35], 3)
        c = np.tile(np.array([200, 194, 178, 255], np.uint8), (12, 1))
        out = bake._median_grass(self, p, c)
        np.testing.assert_array_equal(out[:9], c[:9])
        self.assertTrue((out[9:, 1] > out[9:, 0]).all())

    @staticmethod
    def th_v(x, z):
        return np.zeros_like(x)

    def test_stair_mesh_contract(self):
        for floors in (2, 4, 6):
            _, arrays = escapes._stair_job(((0, 0), (1, 0), (0, 1), 4, 3., 1., 5.))
            self.assertEqual(len(arrays[0]), 4 * firestairs.FLIGHT)
            source = [i if i < 3 else i % 2 for i in range(floors - 1)] + [3]
            spans = [(len(arrays[0]), (2.5, 0), source, 1., 3., 3.25)]
            pos, _, _ = firestairs.mesh(spans, *arrays)
            flight = pos.reshape(floors, firestairs.FLIGHT, 3)
            np.testing.assert_allclose(flight[:, 0, 1], 1 + np.arange(floors) * 3.25)
            np.testing.assert_allclose(flight[:, 324, 1], 1 + np.arange(1, floors + 1) * 3.25)
            self.assertAlmostEqual(float(flight[:, :, 2].max()), arrays[0][:, 2].max() * firestairs.SCALE, places=5)


if __name__ == "__main__":
    unittest.main()
