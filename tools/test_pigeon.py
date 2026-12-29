"""The pigeon's walking and flying over a made-up roof, and its assets. Opens no window."""
import json
import os
import random
import sys
import unittest

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.path.join(ROOT, "src")]
from sandboxes.activities.pigeon import bird, player   # noqa: E402

KEYS = ("fwd", "back", "left", "right", "up", "tap", "fast", "hover", "rollL", "rollR", "tumble", "spin", "free", "yaw", "pitch")
IDLE = dict.fromkeys(KEYS, 0)
A = bird.ASSETS
META = bird.Bird(0).meta


def make(floor=lambda x, z, y: 0., wall=lambda x, z, y: False, wet=lambda x, z, y: False):
    p = player.Player(META, floor, wall, wet, (1e6, 1e6))
    p.place(0, floor(0, 0, 1e9), 0, 0)
    return p


def run(p, seconds, **keys):
    out = []
    for i in range(int(seconds*60)):
        out.append(p.update(1/60, {**IDLE, **keys, "tap": int(i == 0 and keys.get("tap", 0))}))
    return out


class PigeonTest(unittest.TestCase):
    def test_assets(self):
        birds, hoods = (json.loads((A / f).read_text("utf8")) for f in ("birds.json", "hoods.json"))
        self.assertGreaterEqual(len(hoods), 30)
        for i in range(len(hoods)):
            self.assertTrue((A / "hoods" / f"{i:02d}.jpg").is_file(), i)
        for i, b in enumerate(birds):
            self.assertTrue((A / f"{i:02d}.npz").is_file() and (A / f"{i:02d}.jpg").is_file())
            self.assertGreater(len(set(b["names"])), 20)
        have = {f.stem.rstrip("0123456789") for f in (A / "sounds").glob("*.wav")}
        self.assertFalse({e["n"] for m in bird.MOVES for e in bird.SOUNDS.get(m, ())}-have)

    def test_a_tap_is_a_hop_and_a_hold_takes_off(self):
        p = make()
        run(p, .1, up=1, tap=1)
        run(p, 2.5)
        self.assertEqual(p.mode, "ground")
        run(p, 2, up=1, tap=1)
        self.assertEqual(p.mode, "air")
        run(p, 2, fwd=1)
        self.assertGreater(p.y, 60)

    def test_it_comes_down_and_stands(self):
        p = make()
        run(p, 3, up=1, tap=1)
        run(p, 3, fwd=1)
        run(p, 25, back=1)
        self.assertEqual(p.mode, "ground")
        self.assertAlmostEqual(p.y, 0, delta=1)

    def test_walks_and_leaves_a_roof_by_wing(self):
        p = make(lambda x, z, y: 1000. if x < 100 and y >= 1000-1e-6 else 0.)
        self.assertEqual(p.mode, "ground")
        run(p, 8, fwd=1)
        self.assertGreater(p.x, 100)
        run(p, 25, back=1)
        self.assertAlmostEqual(p.y, 0, delta=1)

    def test_never_inside_a_facade(self):
        def solid(x, z, y):
            return x > 800 and y < 3000
        rng = random.Random(1)
        for _ in range(12):
            p = make(lambda x, z, y: 3000. if x > 800 and y >= 3000 else 0., solid)
            run(p, 1.3, up=1, tap=1)
            for _ in range(14):
                for q in run(p, .5, **{k: rng.random() < .4 for k in ("left", "right", "fast", "back", "up")}, fwd=1, yaw=rng.uniform(-2, 2)):
                    self.assertFalse(solid(p.x, p.z, p.y+16))
                    self.assertTrue(np.isfinite([p.x, p.y, p.z]).all())

    def test_skeleton_stays_finite(self):
        rig = bird.Bird(0).rig
        p = make()
        rng = random.Random(2)
        for _ in range(40):
            for c in run(p, .2, **{k: int(rng.random() < .3) for k in KEYS[:12]}):
                pass
            self.assertTrue(np.isfinite(rig.pose(c)).all())


if __name__ == "__main__":
    unittest.main()
