"""Exercise the actual walker height, gait speed and wet mask at a river crossing."""
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace as NS

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from actors import HERO, Walker
import characters
from world import World


class RiverTests(unittest.TestCase):
    def setUp(self):
        self.world = NS(pg2=False, hilly=False, ground_y=lambda *a: 0, level=lambda *a: 0,
                        edges_near=lambda *a: (), points_near=lambda *a: (), hgt=None,
                        surface=lambda x, y: 1 if 0 < x < 12 else 0)
        self.world.wet = lambda *a: World.wet(self.world, *a)

    def test_cross_river(self):
        for fps in (30, 60, 120):
            p = Walker(-1, 0, 0)
            depths = []
            for _ in range(10 * fps):
                p.update(1 / fps, 0, 1, True, self.world)
                depths.append(-p.az)
                self.assertAlmostEqual(p.z, 0)
                self.assertEqual(p.land_v, 0)
                if 5 < p.x < 7:
                    self.assertLess(p.speed, 2)
                if p.x > 13:
                    break
            self.assertTrue(any(0.8 < depth < 1.0 for depth in depths))
            self.assertAlmostEqual(max(depths), 1.43)
            self.assertGreater(p.x, 13)
            self.assertEqual(p.az, 0)

    def test_depth_tracks_character_height(self):
        self.addCleanup(HERO.update, HERO.copy())
        for i, character in enumerate(characters.LIKOVI):
            characters.set_hero(i)
            p = Walker(6, 0, 0)
            for _ in range(60):
                p.update(1 / 60, 0, 0, False, self.world)
            self.assertAlmostEqual(-p.az, 1.43 * HERO["height"], msg=character[0])

    def test_above_and_below_bridge(self):
        w = self.world
        w.hgt, w.surf = [4], [2]
        w.hx = w.hy = 10
        w.cell, w.ncx, w.ncy = 20, 1, 1
        w.dgrid, w.deck_h, w.th = True, lambda *a: 6, lambda *a: 0
        w.level = lambda x, y, z, plat: World.level(w, x, y, z, plat)
        for start, expected in ((6, 6), (0, -1.43)):
            p = Walker(0, 0, 0)
            p.az = start
            for _ in range(60):
                p.update(1 / 60, 0, 0, False, w)
            self.assertAlmostEqual(p.az, expected)


if __name__ == "__main__":
    unittest.main()
