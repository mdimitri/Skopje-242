"""Regression checks for the live vehicle, window and street detail paths."""
from pathlib import Path
import sys
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import actors
import medians
import bake
import carmesh
import carsketch
import escapes
import firestairs
import gl3d
import grass
import lightmap
import render
import vehicles


class StreetDetail(unittest.TestCase):
    def test_rims_face_outward(self):
        for kind in (0, vehicles.IDS.index("Zastava Koral"), vehicles.BUS):
            with patch.object(gl3d, "_mesh_wheel", side_effect=lambda _, p, c: (p, c)):
                x, y, track, (p, c) = gl3d.front_wheel(kind)
            self.assertGreater(c[p[:, 2] > 0, :3].max(), 100)
            for z in (-track, track):
                m = np.reshape(render._wheel_mat(render.rl.matrix_identity(), 1.2, .4, x, y, z), (4, 4))
                self.assertGreater(m[2, 2] * z, 0)
                self.assertAlmostEqual(np.linalg.det(m), 1)

    def test_cabin(self):
        for kind in (2, vehicles.BUS, vehicles.ARTIC_BUS, vehicles.IDS.index("JSP Dvokatnik")):
            if carsketch.path(vehicles.IDS[kind]):           # opaque windows, no cabin
                continue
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
        self.assertEqual(lit(18), 0.)
        self.assertEqual(lit(7), 0.)
        self.assertLess(lit(18.5), lit(19.5))
        self.assertLess(lit(6.5), lit(6))
        phase = lightmap.window_phase
        np.testing.assert_allclose(phase(23.999999, 3), phase(0, 4), atol=1e-6)
        self.assertNotEqual(phase(22, 3), phase(22, 4))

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

    def test_median_planting(self):
        quad = np.array([[0,.35,0],[40,.35,0],[40,.35,3],[0,.35,3]], np.float32)
        tri = quad[medians.QUAD].reshape(-1, 3, 3)
        edge, (p, uv, col) = medians.detail(self, (2, -4), tri)
        self.assertEqual(len(edge[0]), 48)
        np.testing.assert_allclose(np.unique(edge[0][:, 1]), [.30, .35])
        np.testing.assert_allclose(np.unique(edge[0][:, 2]), [0, .19, 2.81, 3], atol=1e-5)
        self.assertTrue(((p[:, 2] > .19) & (p[:, 2] < 2.81)).all())
        np.testing.assert_array_equal(p, medians.detail(self, (2, -4), tri)[1][0])
        slots = col[::6, 3]
        turf = slots >= 112
        self.assertTrue(turf.any() and turf[np.argmax(turf):].all())
        self.assertLessEqual(uv[2::6, 1][turf].max(), .43)
        self.assertGreater(turf.sum(), 500)
        roots = p[::6, ::2]
        distances = grass.cKDTree(roots[~turf]).query(roots[turf])[0]
        self.assertLess(uv[2::6, 1][turf][distances < .23].max(), .23)
        self.assertTrue((slots[~turf] % 16 < 8).all())
        self.assertGreater(len(np.unique(slots[~turf])), 8)
        xz = p[::6, ::2][~turf]
        neighbor = grass.cKDTree(xz).query(xz, k=2)[1][:,1]
        self.assertGreater(np.mean(slots[~turf] == slots[~turf][neighbor]), .4)

    def test_median_respects_wheel_tile(self):
        import zlib
        tile = np.zeros((600, 600), np.uint8)
        tile[:, -20:] = 35
        world = SimpleNamespace(road_surface_tiles={(-1, 0): zlib.compress(tile)}, th_v=self.th_v)
        quad = np.array([[-20,.35,0],[0,.35,0],[0,.35,3],[-20,.35,3]], np.float32)
        _, (p, _, col) = medians.detail(world, (-1, 0), quad[medians.QUAD].reshape(-1, 3, 3))
        self.assertTrue((col[:, 3] < 112).any() and (col[:, 3] >= 128).any())
        self.assertTrue((p[:, 0] >= -10).all())

    def test_grass_budget_and_garden(self):
        world = SimpleNamespace(chunk=120, margin=0, hilly=False, chunks={(0, 0): {"b": [0]}},
                                buildings=[{"bb": (30, 30, 90, 90)}])
        pixels = np.full((128,128,4), [90,160,80,255], np.uint8)
        img = SimpleNamespace(data=grass.rl.ffi.from_buffer(pixels), width=128, height=128)
        with patch.object(grass, "_ensure", return_value=True), patch.object(
                grass.rl, "load_image_from_texture", return_value=img), patch.object(
                grass.rl, "unload_image"), patch.object(grass, "flower_model", side_effect=lambda a: a):
            p, uv, col = grass.build_chunk(world, (0,0), SimpleNamespace(texture=None))
        slots = col[::6, 3]
        blades = slots >= 112
        self.assertEqual(blades.sum(), 7200)
        self.assertEqual(len(np.unique(slots[blades])), 16)
        self.assertTrue((~blades).any() and blades[np.argmax(blades):].all())
        roots, heights = p[::6, ::2], uv[2::6, 1]
        at_bloom = grass.cKDTree(roots[blades]).query(roots[~blades])[1]
        self.assertTrue((heights[blades][at_bloom] < heights[~blades]).all())
        self.assertGreater(heights[blades].max(), .6)
        self.assertFalse(((p[:, ::2] > 30) & (p[:, ::2] < 90)).all(axis=1).any())

    def test_overhead_draw_only_submits_flowers(self):
        rl = grass.rl
        cam = rl.Camera3D(rl.Vector3(5, 65, 12), rl.Vector3(5, 0, 5), rl.Vector3(0, 1, 0), 55, 0)
        model = rl.Model()
        meshes = rl.ffi.new("Mesh[]", 1)
        materials = rl.ffi.new("Material[]", 1)
        model.meshes, model.materials = meshes, materials
        meshes[0].vertexCount = 600
        materials[0].params[0] = 18
        st = SimpleNamespace(grass={(0,0): model}, meshes={}, gsph={})
        state = (None, None, 0, 0, 0, 0, 0, [0]*3, [0]*3, [0], [0]*3, [0], [1], None)
        with patch.object(grass, "_ensure", return_value=state), patch.object(
                gl3d, "SHADOW_TEX", None), patch.object(rl, "set_shader_value"), patch.object(
                rl, "get_shader_location", return_value=-1), patch.object(rl, "set_shader_value_v"), patch.object(
                grass.RL, "DrawMesh") as draw, patch.object(grass.RL, "DrawMeshInstanced") as extra:
            grass.draw(cam, st, SimpleNamespace(chunk=120), 0, overhead=True)
            extra.assert_not_called()
            self.assertEqual(draw.call_count, 1)
            self.assertEqual(draw.call_args.args[0].vertexCount, 18)
            self.assertEqual(meshes[0].vertexCount, 600)

    def test_median_wheels(self):
        car = actors.Body(0, 0, 0, 1)
        edge = actors.axles(1)[0] + .02
        w = SimpleNamespace(road_surface_tiles=True, G=9.81, ground_y=lambda *_: .35,
                            _road_surface_height=lambda x, z: 35 if x > edge else 6)
        car.vx = 1.
        self.assertTrue(actors._median_step(car, w, 0, .04, 0))
        car.vx = 4.
        self.assertFalse(actors._median_step(car, w, 0, .16, 0))
        car.vx = 1.
        car.az = 5.
        self.assertFalse(actors._median_step(car, w, 0, .04, 0))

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
            model = [np.full((9, a.shape[1]), 7, a.dtype) for a in arrays]    # an Ultra model behind the chunk's own mesh
            joined = [np.concatenate(p) for p in zip(arrays, model)]
            for change in spans, [(len(arrays[0]), (2.5, 0), [], 1., 1., 1.)]:
                out = firestairs.mesh(change, *joined, 9)
                self.assertEqual(len(out[0]), len(change[0][2]) * firestairs.FLIGHT + 9)
                np.testing.assert_array_equal(out[0][-9:], model[0])


if __name__ == "__main__":
    unittest.main()
