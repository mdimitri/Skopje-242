"""Check landing recovery timing and the generated run / roll meshes."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
import numpy as np
import actors
import characterart
import charactermotion
import heromesh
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
    # Security uses the police gait by design.
    motion = dict(charactermotion.MOTION)
    assert motion.pop("Obezbeduvanje") == motion["Pandur"]
    assert len(set(motion.values())) == len(motion)
    for arch in (*range(vehicles.PED_COUNT), *range(100, 100 + len(characters.LIKOVI))):
        frames = (0, 1) if arch < 100 and vehicles.PED_IDS[arch] in vehicles.RIDERS else (30, 32)
        poses = [gl3d.ped_visual(arch, 0, frame, 0, 2)[0][0] for frame in frames]
        assert all(len(pos) and np.isfinite(pos).all() for pos in poses), arch
        assert poses[0].shape != poses[1].shape or not np.allclose(poses[0], poses[1]), arch
    for arch in (0, 100, 101):
        for tier in (1, 2, 3):
            for frame in (*range(characterart.STROLL_BASE, characterart.STROLL_BASE + characterart.GAIT_STEPS),
                          *range(characterart.WALK_BASE, characterart.WALK_BASE + characterart.GAIT_STEPS),
                          *range(characterart.RUN_BASE, characterart.RUN_BASE + characterart.GAIT_STEPS),
                          *range(characterart.UMB_STROLL_BASE, characterart.UMB_STROLL_BASE + characterart.GAIT_STEPS),
                          *range(characterart.UMB_WALK_BASE, characterart.UMB_WALK_BASE + characterart.GAIT_STEPS),
                          *range(characterart.UMB_RUN_BASE, characterart.UMB_RUN_BASE + characterart.GAIT_STEPS),
                          characterart.UMB_IDLE, characterart.UMB_JUMP,
                          *range(48, 56)):
                (pos, _, _), grip = characterart.mesh(arch, 0, frame, 0, tier)
                assert len(pos) and np.isfinite(pos).all()
                if characterart.is_umbrella_frame(frame):
                    assert grip is not None and len(grip) == 3 and np.isfinite(grip[2]).all(), (arch, frame)
                if 48 <= frame <= 55:
                    assert abs(float(pos[:, 1].min())) < 1e-5
    # Verify natural stride progression (stroll < walk < run) and bounded vertical head bob (no splits/frog-hop)
    for arch in (0, 100):
        stroll_span = max(float(np.ptp(characterart.mesh(arch, 0, f, 0, 3)[0][0][:, 0]))
                          for f in range(characterart.STROLL_BASE, characterart.STROLL_BASE + characterart.GAIT_STEPS))
        walk_span = max(float(np.ptp(characterart.mesh(arch, 0, f, 0, 3)[0][0][:, 0]))
                        for f in range(characterart.WALK_BASE, characterart.WALK_BASE + characterart.GAIT_STEPS))
        run_meshes = [characterart.mesh(arch, 0, f, 0, 3)[0][0]
                      for f in range(characterart.RUN_BASE, characterart.RUN_BASE + characterart.GAIT_STEPS)]
        run_span = max(float(np.ptp(m[:, 0])) for m in run_meshes)
        run_head_bob = float(np.ptp([float(m[:, 1].max()) for m in run_meshes]))
        assert 0.45 < stroll_span < walk_span < run_span < 1.35, (arch, stroll_span, walk_span, run_span)
        assert run_head_bob < 0.14, (arch, run_head_bob)
    # Verify weapon stances and attack animations produce valid finite poses and grips
    weapon_frames = (
        characterart.GUN1_IDLE, *range(characterart.GUN1_WALK_BASE, characterart.GUN1_WALK_BASE + 8),
        *range(characterart.GUN1_RUN_BASE, characterart.GUN1_RUN_BASE + 8),
        *range(characterart.GUN1_FIRE_BASE, characterart.GUN1_FIRE_BASE + 4),
        characterart.GUN2_IDLE, *range(characterart.GUN2_WALK_BASE, characterart.GUN2_WALK_BASE + 8),
        *range(characterart.GUN2_RUN_BASE, characterart.GUN2_RUN_BASE + 8),
        *range(characterart.GUN2_FIRE_BASE, characterart.GUN2_FIRE_BASE + 4),
        characterart.RPG_IDLE, *range(characterart.RPG_WALK_BASE, characterart.RPG_WALK_BASE + 8),
        *range(characterart.RPG_RUN_BASE, characterart.RPG_RUN_BASE + 8),
        *range(characterart.RPG_FIRE_BASE, characterart.RPG_FIRE_BASE + 4),
        *range(60, 68),
        *range(characterart.SLASH_BASE, characterart.SLASH_BASE + 8),
        *range(characterart.PUNCH_BASE, characterart.PUNCH_BASE + 4),
        *range(characterart.KICK_BASE, characterart.KICK_BASE + 4),
        *range(characterart.SNIP_BASE, characterart.SNIP_BASE + 4),
    )
    for frame in weapon_frames:
        (pos, _, _), grip = characterart.mesh(100, 0, frame, 0, 3)
        assert len(pos) and np.isfinite(pos).all() and grip is not None and np.isfinite(grip[0]).all(), frame
    # Heroes: hands reach what they hold, feet stand on the ground, the free hands' things go away
    heroes = [hero[0] for hero in characters.LIKOVI]
    assert heromesh.HAND.keys() == {*heroes, *vehicles.PED_IDS}
    for key in heroes:
        arch = characterart._HERO_IDS[key]
        for tier in (1, 2, 3):
            carrying = characterart.mesh(arch, 0, 12, 0, tier)[0][0]
            busy = characterart.mesh(arch, heromesh.BUSY, 12, 0, tier)[0][0]
            assert len(busy) < len(carrying) or key in ('kumplung', 'mile', 'mali'), (key, tier)        # these three carry nothing
            assert abs(float(busy[:, 1].min())) < .03, (key, tier)
        for frame in (*weapon_frames, *range(40, 56), 2, 3, 13, 16, 17, 80, 88):
            arrays, grip = characterart.mesh(arch, 0, frame, 0, 3, True)
            assert all(np.isfinite(a).all() for a in arrays) and np.isfinite(grip[0]).all(), (key, frame)
        (pos, _, _), grip = characterart.mesh(arch, 0, characterart.UMB_IDLE, 0, 3)
        assert grip[2][1] + .76 > pos[:, 1].max() - .02, key                       # canopy rim above the head
        bars = characterart.mesh(arch, 0, 13, 0, 3)[1]
        assert np.allclose((bars[0], bars[2]), ((.76, .97, .26), (.76, .97, -.26)), atol=.06), (key, bars)
        swing = characterart.mesh(arch, 0, 64, 0, 3)[1]
        assert np.linalg.norm(np.subtract(swing[0], swing[2])) < .09, (key, swing)      # both fists on the bat
        # the live face: untouched while silent and unwatched, eyes on the target, the chin drops with the voice
        for tier, frame in ((3, 12), (2, 12), (3, characterart.RUN_BASE + 3), (3, characterart.GUN2_IDLE)):
            pos = characterart.mesh(arch, 0, frame, 0, tier)[0][0]
            face = heromesh.LiveFace(key, 0, frame, tier, pos)
            names = np.array(face.m.materials)[face.ids]
            assert np.allclose(face.turn @ face.turn.T, np.eye(3), atol=1e-3), (key, frame)
            assert face.corners((0., np.zeros(3), 0.)) is None
            eyes = face.turn @ face.eyes + face.move
            target = eyes + face.turn @ (.6, .3, 3.)
            out = face.corners((1., target, 0.))
            assert np.isfinite(out).all(), (key, tier)
            for at, q, rest in face.sides if tier == 3 else ():
                centre = face.turn @ (face.m.pos[face.ids[at[0]]] - q[0]) + face.move
                gaze = out[at][names[at] == "Pupil"].mean(axis=0) - centre
                assert heromesh._unit(gaze) @ heromesh._unit(target - eyes) > .999, (key, tier, frame)
            assert np.allclose(np.delete(out, np.concatenate([e[0] for e in face.sides]), axis=0),
                               np.delete(face.built, np.concatenate([e[0] for e in face.sides]), axis=0))
            open_ = face.corners((0., target, 1.))
            assert ((open_ - face.built)[:face.m.live] @ face.turn[:, 1]).min() < -.8 * heromesh.JAW_DROP / face.m.face_scale, key
            assert np.allclose(face.corners((0., target, 0.)), face.built), key                       # and closes again
    # Verify umbrella pose differs from non-umbrella pose (left arm raised)
    p_no_umb = characterart.mesh(100, 0, characterart.WALK_BASE, 0, 3)[0][0]
    p_umb = characterart.mesh(100, 0, characterart.UMB_WALK_BASE, 0, 3)[0][0]
    assert not np.allclose(p_no_umb, p_umb)
    world = FlatWorld()
    # Static jump: normal jump, no rollover on landing
    player = actors.Walker(0, 0, 0)
    player.update(.01, 0, 0, False, world, True)
    for _ in range(150):
        player.update(.01, 0, 0, False, world)
    assert player.roll_t == 0 and player.land_v > 4

    # Walk jump: normal jump, no rollover on landing
    player = actors.Walker(0, 0, 0)
    for _ in range(20):
        player.update(.01, 0, 1, False, world)
    player.update(.01, 0, 1, False, world, True)
    for _ in range(150):
        player.update(.01, 0, 1, False, world)
    assert player.roll_t == 0 and player.land_v > 4

    # Running jump: rollover on landing
    player = actors.Walker(0, 0, 0)
    for _ in range(20):
        player.update(.01, 0, 1, True, world)
    player.update(.01, 0, 1, True, world, True)
    for _ in range(150):
        player.update(.01, 0, 1, True, world)
        if player.roll_t:
            break
    assert player.roll_t > 0 and player.land_v > 4
    for _ in range(110):
        player.update(.01, 0, 0, False, world)
    assert player.roll_t == 0

    # NPC vault/leap: rollover only if running
    peds = actors.Peds.__new__(actors.Peds)
    peds.w = world
    peds.adopt = lambda *a, **kw: None
    npc_walk = actors.Ped()
    npc_walk.vault_path = (0.0, 0.0, 2.0, 0.0, 0.75)
    npc_walk.vault = npc_walk.vault_t = 0.2
    npc_walk.traffic_run = False
    peds._advance_vault(npc_walk, 0.25)
    assert npc_walk.roll_t == 0.0

    npc_run = actors.Ped()
    npc_run.vault_path = (0.0, 0.0, 2.0, 0.0, 0.75)
    npc_run.vault = npc_run.vault_t = 0.2
    npc_run.traffic_run = True
    peds._advance_vault(npc_run, 0.25)
    assert npc_run.roll_t > 0.0

    player.az, player.vz, player.z = .06, -1, .06
    player.update(.05, 0, 0, False, world)
    assert player.roll_t == 0


if __name__ == '__main__':
    test()
    print('Character animation checks passed')
