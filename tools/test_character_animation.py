"""Check landing recovery timing and the generated run / roll meshes."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
import numpy as np
import actors
import characterart
import charactermotion
import characters
import gl3d
import vehicles


class FlatWorld:
    pg2 = hilly = False

    def ground_y(self, x, y): return 0
    def level(self, x, y, z, platform): return 0
    def edges_near(self, x, y, radius): return ()
    def points_near(self, x, y, radius): return ()


def test():
    assert set(charactermotion.MOTION) == {row[0] for row in characterart._CAST}
    assert len(set(charactermotion.MOTION.values())) == len(charactermotion.MOTION)
    for arch in (*range(vehicles.PED_COUNT), *range(100, 100 + len(characters.LIKOVI))):
        frames = (0, 1) if arch < 100 and vehicles.PED_IDS[arch] in vehicles.RIDERS else (30, 32)
        poses = [gl3d.ped_visual(arch, 0, frame, 0, 2)[0][0] for frame in frames]
        assert all(len(pos) and np.isfinite(pos).all() for pos in poses), arch
        assert poses[0].shape != poses[1].shape or not np.allclose(poses[0], poses[1]), arch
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
