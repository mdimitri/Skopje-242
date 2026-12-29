"""Coins in the fountain: a throw costs ten denari and lands in the water, picking up pays what lay there."""
import math
import random
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace as NS

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import wishes  # noqa: E402


class Coins(unittest.TestCase):
    def setUp(self):
        self.w = wishes.Wishes(NS(wishes=[(0., 0., 4., 11.4, .2)]), random.Random(1))
        self.events = []
        self.s = NS(mode="foot", walker=NS(x=13., y=0., az=.7, h=math.pi, health=100), money=100, ev=lambda k, **d: self.events.append(k))
        self.coins = self.w.basins[0][1]

    def test_throw(self):
        self.coins.clear()
        self.w.update(self.s, .02, True, False)
        self.assertEqual(self.w.hint, wishes.T_THROW)
        self.w.update(self.s, .02, True, True)
        self.w.update(self.s, .02, True, True)              # too soon for a second one
        self.assertEqual((self.s.money, len(self.coins)), (90, 1))
        for _ in range(60):
            self.w.update(self.s, .02, True, False)
        self.assertEqual(self.events, ["wish_throw", "wish"])
        self.assertTrue(4. < math.hypot(*self.coins[0][:2]) < 11.4)

    def test_broke(self):
        self.s.money, self.coins[:] = 9, []
        self.w.update(self.s, .02, True, True)
        self.assertEqual((self.s.money, self.events, self.coins), (9, ["wish_broke"], []))

    def test_take(self):
        self.coins[:] = [[8., 0., 5, 0., 0., None], [8.5, .5, 10, 0., 0., None], [-8., 0., 50, 0., 0., None]]
        self.assertFalse(self.w.take(self.s))               # too far from outside
        self.s.walker.x, self.s.walker.az = 8.2, -.24       # wading
        self.w.update(self.s, .02, True, False)
        self.assertEqual(self.w.hint, wishes.T_TAKE)
        self.assertTrue(self.w.take(self.s))
        self.assertEqual((self.s.money, len(self.coins)), (115, 1))

    def test_far_and_no_fountain(self):
        self.s.walker.x = 40.
        self.w.update(self.s, .02, True, True)
        self.assertEqual((self.w.hint, self.s.money), ("", 100))
        wishes.Wishes(NS()).update(self.s, .02, True, True)


if __name__ == "__main__":
    unittest.main()
