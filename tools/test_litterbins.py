"""Headless checks of the litter bins: a car or a kick knocks one over, it leaves its place and comes to rest on its side."""
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import actors
import chaos
import litterbins
from world import World


def scene():
    w = object.__new__(World)
    vars(w).update(cg=16.0, pgrid={}, hide_extra={}, broken=[], broken_extra=[], broken_ver=0, trees=(), tree_state={}, shedding={},
                   fallen=[], solid_posts=set(), litter_sites=[(5.0, 0.0, 0, 0.0)])
    w.ground_y = w.th = lambda *_: 0.0
    w.pgrid[0, 0] = [(5.0, 0.0, litterbins.RADIUS, -0.4, litterbins.HEIGHT)]
    events = []
    sim = SimpleNamespace(w=w, bodies=[], events=events, ev=lambda name, **d: events.append((name, d)))
    sim.chaos = chaos.Chaos(sim)
    sim.litter = litterbins.LitterBins(sim)
    return sim, w


class LitterBinTests(unittest.TestCase):
    def test_car_knocks_a_bin_over(self):
        sim, w = scene()
        car = actors.Body(3.2, 0.0, 0.0, 1)
        car.vx = 12.0
        for _ in range(20):
            car.x += car.vx / 60
            hits = actors.collide_static(car, w)
            if hits:
                break
        self.assertEqual(hits[0][0], "break")
        self.assertGreater(car.vx, 10.0)
        self.check_down(sim, w)

    def test_kick_throws_the_bin_itself_once(self):
        sim, w = scene()
        sim.chaos.smash(w.points_near(5, 0, 1)[0], 10.0, 0.0, 7.0)
        self.check_down(sim, w)

    def check_down(self, sim, w):
        self.assertEqual(len(sim.chaos.bins), 1)
        self.assertEqual(list(sim.litter.near(5, 0)), [])
        self.assertEqual(w.points_near(5, 0, 1), [])
        self.assertIn("litter_spill", [k for k, _ in sim.events])
        for _ in range(300):
            sim.chaos.update(1 / 60)
        bin_ = sim.chaos.bins[0]
        self.assertGreater(bin_[0], 7.0)
        self.assertAlmostEqual(bin_[6] % 180, 90, delta=1)
        self.assertAlmostEqual(bin_[2], 0.22, delta=0.05)
        for _ in range(60 * 35):
            sim.chaos.update(1 / 60)
        self.assertEqual(sim.chaos.bins, [])


if __name__ == "__main__":
    unittest.main()
