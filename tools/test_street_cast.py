"""Cross-system checks for adult spawning and the street cast."""
import random
import unittest

import numpy as np
from test_npclife import _make_fake_sim
import actions
import action_sets
import actors
import bible_lines
import bump_lines
import convo
import npclife
import peds_lines
import problems
import speech
import vehicles as v
from modelpool import _job
from street_cast import ROLES
from street_dialogue import STORIES


class CastTests(unittest.TestCase):
    def test_population(self):
        self.assertEqual(len(v.PED_IDS), len(set(v.PED_IDS)))
        self.assertLessEqual(v.PED_COUNT, 100)
        self.assertEqual(ROLES.keys(), STORIES.keys())
        self.assertEqual(len(v.WOMEN), 37)
        self.assertEqual(v.PED_COUNT - len(v.CHILDREN) - 1, 74)
        for indices, weights in [(range(v.PED_COUNT), v.PED_W), (v.WALKERS, v._WALK_WEIGHTS)]:
            totals = dict(m=0, f=0, c=0)
            for i, weight in zip(indices, weights):
                key = v.PED_IDS[i]
                g = speech.voice_kind(v.PED_NAMES[i] + "#123")[0]
                self.assertEqual(g, "c" if key in v.CHILDREN else "f" if key in v.WOMEN else "m", key)
                totals[g] += weight
            self.assertAlmostEqual(totals["m"], totals["f"])
        for i in [v.PLAYER, v.SOLDIER, v.BOUNCER, v.PARAMEDIC, v.PATAR]:
            self.assertEqual(v.PED_W[i], 0)

    def test_dialogue(self):
        rng = random.Random(482)
        for key, role in ROLES.items():
            i = v.PED_IDS.index(key)
            self.assertIn(i, v.WALKERS)
            self.assertGreater(v.PED_W[i], 0)
            self.assertEqual(speech.profile(v.PED_NAMES[i] + "#12")["g"], "f", key)
            self.assertIn(STORIES[key].problem, problems.for_arch(key))
            self.assertGreaterEqual(peds_lines.count(key), 100, key)
            self.assertIn(STORIES[key].quote, v.PED_LINES[i])
            self.assertEqual(bible_lines.style_of(key), role.style)
            for lang in range(3):
                self.assertTrue(convo.opener(convo.pick(role.style, rng, lang)))
                self.assertTrue(peds_lines.fight_extra(key, lang, rng))
            for stage in range(4):
                self.assertTrue(bump_lines.line(key, stage, rng))
            for stars in range(1, 7):
                templates = peds_lines.WANTED_PANIC[stars - 1]
                self.assertTrue(any("{topic}" in line for line in templates))
                responses = {line.format(topic=STORIES[key].topic) for line in templates}
                self.assertIn(peds_lines.wanted_panic(key, stars, rng), responses)
            self.assertIn(STORIES[key].topic, peds_lines.gun_reaction(key, rng))
            self.assertEqual(len(set(action_sets.FIDGETS[key])), 20)
            self.assertTrue(set(action_sets.FIDGETS[key]) <= actions.CLIPS.keys())
            for moving in (False, True):
                self.assertTrue(actions.pick(key, moving, rng))

    def test_personal_routines(self):
        for key, role in ROLES.items():
            with self.subTest(key=key):
                actions.LIVE.clear()
                self.addCleanup(actions.LIVE.clear)
                sim = _make_fake_sim()
                sim.clock.hour = role.hour
                life = npclife.NpcLife(sim, sim.w.pois)
                p = actors.Ped()
                p.arch, p.remote = v.PED_IDS.index(key), False
                sim.peds.list.append(p)
                st = life.ensure(p)
                self.assertEqual(st.profile["role"], role.routine)
                self.assertIn(STORIES[key].task, st.current.summary)
                self.assertEqual(st.current.domain, role.domain)
                p.x, p.y = st.goal
                sim.focus = lambda: (p.x, p.y, 0)
                life.update(.1, lambda *a, **k: None)
                self.assertEqual(actions.LIVE[id(p)].name, role.gesture)
                chat = life.start_chat(p)
                self.assertEqual(chat.choose(1, 0, 0), STORIES[key].offer)
                self.assertIn(STORIES[key].response, chat.answer()[0])
                self.assertNotIn(STORIES[key].offer, [r[0] for r in chat.rows(0, 0)])
                p.encounter = 0
                sim.clock.hour = (role.hour + 4) % 24
                for _ in range(2):
                    actions.LIVE.clear()
                    life.update(10, lambda *a, **k: None)
                self.assertIn(STORIES[key].finish, st.current.summary)

    def test_animation(self):
        self.assertLessEqual(len(actions.NAMES) * 64, actions.SPAN)
        for key, role in ROLES.items():
            arch = v.PED_IDS.index(key)
            for tier in (1, 2, 3):
                poses = []
                for step in (8, 16):
                    frame = actions.code(actions.STAND, role.gesture, step)
                    self.assertEqual(actions.decode(frame), (actions.STAND, role.gesture, step))
                    (pos, uv, rgb, normals), _ = _job(("ped", arch, 2, frame, 3, tier))
                    for arr in (pos, uv, rgb, normals):
                        self.assertTrue(np.isfinite(arr).all(), (key, tier))
                    poses.append(pos.copy())
                self.assertFalse(np.allclose(*poses), (key, tier))


if __name__ == "__main__":
    unittest.main()
