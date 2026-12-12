"""Actor shadows and vehicle lights without an OpenGL context."""
import os
import sys
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))
import night
import render


class ActorShadows(unittest.TestCase):
    def setUp(self):
        self.r = render.Renderer.__new__(render.Renderer)
        self.r.lamp_cells = {(0, 0): [(0, 0, None)]}

    def test_nearest_across_cell_boundary(self):
        self.r.lamp_cells[(-1, 0)] = [(-8, 0, None)]
        self.assertLess(self.r._lamp_shadow(-1, 0)[0], 0)
        self.assertGreater(self.r._lamp_shadow(-7, 0)[0], 0)
        self.assertIsNone(self.r._lamp_shadow(20, 0))
        self.assertIsNone(self.r._lamp_shadow(21, 0))

    @patch.object(render, "RL")
    def test_one_quad_per_lit_actor(self, gpu):
        r = self.r
        r._sh_k, r._sh_c = (-1, 0, 1), (0, 0)
        r._sh_cap = 4
        r._sh_pos = np.empty((24, 3), np.float32)
        r._sh_col = np.empty((24, 4), np.uint8)
        mesh = SimpleNamespace()
        r._sh_model = SimpleNamespace(meshes=[mesh], materials=[None])
        r._sh_ident = None
        items = [(x, 0, 0, 2, 1, 80, 0, 1.5) for x in (0, 10, 19, 20)]
        r._shadow_batch(items, 1)
        gpu.DrawMesh.assert_called_once()
        self.assertEqual(mesh.triangleCount, 6)
        self.assertEqual(r._sh_col[:18:6, 3].tolist(), [80, 40, 4])
        self.assertGreater(r._sh_pos[6:12, 0].mean(), 10)
        r._shadow_batch(items, 0)
        self.assertEqual(mesh.triangleCount, 8)
        self.assertLess(r._sh_pos[6:12, 0].mean(), 10)

    @patch.object(night.gl3d, "set_spots")
    def test_traffic_skips_rays(self, upload):
        n = night.Night.__new__(night.Night)
        n._spot_new, n._vel, n.og = [], (0, 0), {(0, 0): [(5, -2, 5, 2, 4)]}
        with patch.object(night, "GPU_BEAMS", True), patch.object(n, "_hero_hits") as rays:
            n._beam_r(None, 0, 0, 1, 0, 150, base_gy=0)
            n._spot_flush((0, 0), 0)
            rays.assert_not_called()
            self.assertEqual(upload.call_args.args[0][0][9], ())

    @patch.object(night.gl3d, "_sun_shaders", [])
    @patch.dict(night.gl3d._lamp_state)
    def test_only_player_uploads_wall_samples(self):
        n = night.Night.__new__(night.Night)
        n._spot_new, n._vel, n.og = [], (0, 0), {(0, 0): [(5, -2, 5, 2, 4)]}
        with patch.object(night, "GPU_BEAMS", True):
            n._beam_r(None, 0, 0, 1, 0, 150, base_gy=0)
            n._hero_beam_r(1, 0, 1, 0, 150, 36, 0.54, 0, 1, None)
            n._spot_flush((0, 0), 0)
        state = night.gl3d._lamp_state
        self.assertEqual(state["ns"], 2)
        self.assertAlmostEqual(state["sa"][0], 0.8)
        self.assertEqual(len(state["sr"]), 16)
        self.assertLess(state["sr"][8], 1)

    def test_vehicle_glow_halves_after_clamping(self):
        n = night.Night.__new__(night.Night)
        n._proj = lambda *args: (10, 10, 1)
        n._cp, n._cam_basis = (0, 0, 0), (1,) * 13
        n.street, n._sw, n._sh, n._glow_q = False, 20, 20, []
        for alpha in (100, 240):
            for vehicle in (False, True):
                n._glow(None, 1, 0, 0, 2, (255, 255, 255), alpha, 0, vehicle)
        self.assertEqual([q[-1] for q in n._glow_q], [135, 67, 255, 127])


if __name__ == "__main__":
    unittest.main()
