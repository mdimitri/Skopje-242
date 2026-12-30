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
        self.r.riverlife = None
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
            n.w = SimpleNamespace()
            n._spot_flush((0, 0), 0)
        state = night.gl3d._lamp_state
        self.assertEqual(state["ns"], 2)
        self.assertAlmostEqual(state["sa"][0], 0.8)
        self.assertEqual(len(state["sr"]), 32)
        self.assertLess(state["sr"][16], 1)

    def test_player_beam_shadows(self):
        n = night.Night.__new__(night.Night)
        n.og, n.w = {}, SimpleNamespace(pgrid={(0, 0): [(10, 4, 0.22, -1, 6.5)]}, cg=16.0)
        own, car, person = (-2, 0, 0, 2.1, 0.9, 80, 0, 1.5), (12, 0, 0, 2.1, 0.9, 70, 0, 1.5), (8, -3, 0, 0.14, 0.24, 60, 0, 1.75)
        n.footprints = [own, car, person, (12, 11, 0, 2.1, 0.9, 70, 0, 1.5), (40, 0, 0, 2.1, 0.9, 70, 0, 1.5),
                        (-9, 0, 0, 2.1, 0.9, 70, 0, 1.5), (12, 0, 0, 2.1, 0.9, 70, 9, 1.5), (9, 0, 0, 2.1, 0.9, 70, -6, 1.5)]
        length, spread, half = 20.0, 0.486, 0.6
        self.assertEqual(len(n._beam_occluders(-0.3 - half / spread, 0, 0.7, 1, 0, half / spread, length + half / spread, spread)), 4)     # car, person, post and the own car (it never blocks, see below)
        reach = n._beam_reach(-0.3, 0, 0.7, 1, 0, length, spread, half, 0)
        lit = lambda x, z: x + 0.3 < length * reach[round((min(1, max(-1, -z / ((x + 0.3) * spread + half))) * 0.5 + 0.5) * 31)]      # as gl3d.spotLight
        self.assertTrue(lit(9.8, 0) and lit(13.5, 0) and lit(7.9, -3) and lit(15, -3.5))
        self.assertFalse(lit(17, 0) or lit(11, -3 * 11.6 / 8.6) or lit(13, 5))
        n.footprints, n.w = [own], SimpleNamespace()
        self.assertEqual(n._beam_reach(-0.3, 0, 0.7, 1, 0, length, spread, half, 0), [1.0] * 32)

    def test_legacy_helicopter_call(self):
        import polpads
        self.assertIsNone(polpads.draw_beams(None, None, None))

    def test_proxy_keeps_animated_ped_and_attached_parts(self):
        from renderer_v2.motion import LIVE
        from street_cast import ROLES
        from vehicles import PED_IDS
        car = SimpleNamespace(x=1, y=2, az=0, h=0, pitch=0, roll=0,
                              model=SimpleNamespace(meshes=[SimpleNamespace(vaoId=1)]))
        ped = SimpleNamespace(x=3, y=4, gz=0, h=0, spin=0, arch=1, pose="", mode="walk", vault=0)
        sim = SimpleNamespace(traffic=SimpleNamespace(cars=[car]), bodies=[], mode="car",
                              peds=SimpleNamespace(list=[ped]), litter=SimpleNamespace(near=lambda *_: ()),
                              chaos=SimpleNamespace(bins=[]))
        generation = object()
        matrix = render._rigid_mat(2, 0, 4, 0)
        self.r.ped_models = {}
        self.r.motion = SimpleNamespace(parts={
            ("ped", id(ped)): (2, generation, "pose", matrix),
            ("held", id(ped), 1): (3, generation, "held", matrix)})
        with patch.dict(LIVE, {2: generation, 3: generation}), patch.dict(
                render.gl3d.SHADOW_PROXY, {1: SimpleNamespace(meshes=["proxy"])}):
            for arch in [1, *(PED_IDS.index(key) for key in ROLES)]:
                with self.subTest(arch=arch):
                    ped.arch = arch
                    parts = list(self.r.shadow_actors(sim, 0, 0))
                    self.assertEqual([mesh for mesh, _ in parts], ["proxy", "pose", "held"])
                    self.assertEqual(parts[-1][1].m12, ped.x)

    def test_helicopters_keep_tail_glow_without_beams(self):
        for kind in (night.vehicles.HELI, night.vehicles.POLHELI):
            lights = night.Night.__new__(night.Night)
            with patch.object(lights, "_glow") as glow, patch.object(lights, "_beam_r") as beam:
                lights._lights(None, 0, 0, 0, kind, 1, 1, False, base_gy=30)
                beam.assert_not_called()
                glow.assert_called_once()
                self.assertEqual(lights._hl, [])

    def test_vehicle_glow_halves_after_clamping(self):
        n = night.Night.__new__(night.Night)
        n._proj = lambda *args: (10, 10, 1)
        n._cp, n._cam_basis = (0, 0, 0), (1,) * 13
        n.street, n._sw, n._sh, n._glow_q = False, 20, 20, []
        for alpha in (100, 240):
            for vehicle in (False, True):
                n._glow(None, 1, 0, 0, 2, (255, 255, 255), alpha, 0, vehicle)
        expected = [int(alpha * 0.48) for alpha in (135, 67, 255, 127)]
        self.assertEqual([q[-1] for q in n._glow_q], expected)


if __name__ == "__main__":
    unittest.main()
