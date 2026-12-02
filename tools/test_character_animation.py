"""Check landing recovery timing and the generated run / roll meshes."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
import numpy as np
import actors
import characterart


class FlatWorld:
    pg2 = hilly = False

    def ground_y(self, x, y): return 0
    def level(self, x, y, z, platform): return 0
    def edges_near(self, x, y, radius): return ()
    def points_near(self, x, y, radius): return ()


def test():
    for arch in (0, 100, 101):
        for tier in (1, 2, 3):
            for frame in (*range(30, 38), *range(48, 56)):
                (pos, _, _), _ = characterart.mesh(arch, 0, frame, 0, tier)
                assert len(pos) and np.isfinite(pos).all()
                if 48 <= frame <= 55:
                    assert abs(float(pos[:, 1].min())) < 1e-5
    world = FlatWorld()
    player = actors.Walker(0, 0, 0)
    player.update(.01, 0, 0, False, world, True)
    for _ in range(150):
        player.update(.01, 0, 0, False, world)
        if player.roll_t:
            break
    assert player.roll_t > 0 and player.land_v > 4
    for _ in range(110):
        player.update(.01, 0, 0, False, world)
    assert player.roll_t == 0
    player.az, player.vz, player.z = .06, -1, .06
    player.update(.05, 0, 0, False, world)
    assert player.roll_t == 0


if __name__ == '__main__':
    test()
    print('Character animation checks passed')
