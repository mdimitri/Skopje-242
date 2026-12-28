"""Regression cases for streamed buildings and player movement."""
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import actors
import characterart
import characters
import ultrabld
import vehicles
from world import World


class Movement(unittest.TestCase):
    def test_shared_corner(self):
        w = World.__new__(World)
        w.buildings = [{"ring": [(0,0), (x,0), (x,4), (0,4)], "h": 5.} for x in (-4, 4)]
        w.plats = [(1, w.buildings[0]["ring"], 5.)]
        w.ultra_roofs = {0: None, 1: None}
        w.th_v = lambda x, z: np.zeros_like(x)
        w._deck_tops = lambda: {}
        _, grid = w._platforms()
        self.assertEqual({p[4] for p in grid[0,0]}, {0, 1})

    def test_roof_jump(self):
        def slab(a, b, y):
            return [(a,y,0), (b,y,0), (b,y,6), (b,y,6), (a,y,6), (a,y,0)]
        with tempfile.TemporaryDirectory() as folder:
            path = str(Path(folder) / "roof.bin")
            np.array(slab(0, 7, 5) + slab(3, 6, 6), "f").tofile(path)
            w = World.__new__(World)
            w.ultra_roofs = {1: (path, [0,12], 2., 8., 0., 0.)}
            w.pg2 = {(0,0): [(1, [(0,0),(7,0),(7,6),(0,6)], 8., (0,0,7,6), 1)]}
            w.hilly, w.dgrid = False, {}
            w.ground_y = lambda x,z: 0.
            w.points_near = lambda *a: ()
            w.wet = lambda *a: False
            p = actors.Walker(1., 3., 0.)
            p.az = 7.
            for _ in range(60):
                p.update(1/60, 0, 1, False, w)
            self.assertTrue(2.8 < p.x < 3 and p.az == 7.)
            for i in range(65):
                p.update(1/60, 0, float(i < 20), False, w, jump=i == 0)
            self.assertTrue(3 < p.x < 6 and p.az == 8., (p.x,p.az))

    def test_wall_dip(self):
        w = SimpleNamespace(th_v=lambda x,z: -np.sin(np.pi*x/4))
        pos = np.array([(0,0,0),(4,0,0),(4,6,0),(0,0,0),(4,6,0),(0,6,0)], "f")
        uv = np.array([(0,2),(1,2),(1,0),(0,2),(1,0),(0,0)], "f")
        out, _ = ultrabld.ground_walls(w, pos, uv)
        self.assertLess(out[0,1], -1.)
        self.assertEqual(out[2,1], 6.)
        self.assertEqual(pos[0,1], 0.)

    def test_pedal_meshes(self):
        for arch in range(100, 100 + len(characters.LIKOVI)):
            for tier in (1, 2, 3):
                poses = [characterart.mesh(arch, 0, characterart.PEDAL_BASE+j, 0, tier)[0][0]
                         for j in (0, 6, 12, 18)]
                for v in poses[1:]:
                    self.assertGreater(np.max(abs(v-poses[0])), .06, (arch,tier))

    def test_freewheel(self):
        bike = actors.Body(0, 0, 0, vehicles.EXTRA.index("bike"))
        bike.vx = 4.
        w = SimpleNamespace(hilly=False, surface=lambda x, z: 1)
        actors.drive(bike, 1., 0., False, .016, w)
        phase = bike.crank
        self.assertGreater(phase, 0.)
        actors.drive(bike, 0., 0., False, .016, w)
        self.assertEqual(bike.crank, phase)


if __name__ == "__main__":
    unittest.main()
