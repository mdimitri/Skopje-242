"""Guests of the Ultra terraces: they sit on the chairs of the model by the hour, and leave when the player does."""
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace as NS

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import terraces  # noqa: E402

SEATS = [[[10. + 5 * t + k, 5., 1., 0.] for k in range(4)] for t in range(3)]


def sim(hour, at=(12., 9.)):
    return NS(client=False, clock=NS(hour=hour), focus=lambda: (*at, 0.), mode="foot", walker=NS(x=at[0], y=at[1]), peds=NS(list=[]), ev=lambda *a, **k: None)


class Guests(unittest.TestCase):
    def setUp(self):
        self.t = terraces.Terraces(NS(terraces=[{"walk": [10., 7., 18., 7.], "tables": SEATS}], ground_y=lambda x, z: 1.))

    def run_for(self, s, seconds):
        for _ in range(int(seconds * 30)):
            self.t.update(s, 1 / 30)

    def test_evening_and_night(self):
        s = sim(20)
        self.run_for(s, 20)
        guests = [p for p in s.peds.list if p.pose in ("sit", "sit_cross")]
        self.assertGreater(len(guests), 3)
        self.assertEqual(len({(p.x, p.y) for p in guests}), len(guests))
        self.assertTrue(all([p.x, p.y] in [c[:2] for q in SEATS for c in q] for p in guests))
        waiter, = (p for p in s.peds.list if p not in guests)
        self.assertAlmostEqual(waiter.y, 7., places=1)
        s.clock.hour = 4
        self.run_for(s, 2)
        self.assertEqual(s.peds.list, [])

    def test_far(self):
        s = sim(12)
        self.run_for(s, 2)
        self.assertTrue(s.peds.list)
        s.focus = lambda: (400., 400., 0.)
        self.run_for(s, 2)
        self.assertEqual(s.peds.list, [])


if __name__ == "__main__":
    unittest.main()
