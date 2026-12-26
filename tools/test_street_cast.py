"""Cross-system checks for adult spawning and the street cast."""
import random
import unittest

import numpy as np
from test_npclife import _make_fake_sim
import actions
import action_lines
import heromesh
import talk
from street_details import DETAILS
from street_motion import MOTIONS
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
                self.assertIn(DETAILS[key].follow_up, st.current.summary)
                st.pick_next(sim.clock.hour, False, life.rng)
                self.assertIn(STORIES[key].finish, st.current.summary)

    def test_speech_depth(self):
        from street_wit import VOICES
        jokes = set()
        for key in ROLES:
            with self.subTest(key=key):
                lines = action_lines.LINES[key]
                spoken = sum(row[2] for row in action_sets.actions_of(key))
                self.assertEqual(len(lines), spoken)
                variants = [line for group in lines for line in group.split("|")]
                self.assertGreaterEqual(len(set(variants)), 250)
                self.assertTrue(all(0 < len(line) <= 88 and "{" not in line for line in variants))
                self.assertGreaterEqual(len(peds_lines.TOPICS[key]), 12)
                self.assertGreaterEqual(len(problems.TYPE[key]), 3)
                self.assertGreaterEqual(len(peds_lines.TYPE_HIT[key]), 2)
                self.assertGreaterEqual(sum("w" in row[1] for row in action_sets.actions_of(key)), 14)
                self.assertEqual(len(set(talk.STEREO[key])), 10)
                self.assertFalse(jokes.intersection(talk.STEREO[key]))
                jokes.update(talk.STEREO[key])
                self.assertEqual(set(VOICES[key].jokes), set(talk.STEREO[key]))
                self.assertEqual(bible_lines.bump(key, 0, 0), DETAILS[key].warning)
                ped = actors.Ped()
                ped.arch = v.PED_IDS.index(key)
                self.assertEqual(talk.persona_of(ped, random.Random(8))[1], key)
        self.assertEqual(len(jokes), 330)

    def test_alternative_and_emotional_context(self):
        from street_wit import VOICES
        for key, role in ROLES.items():
            with self.subTest(key=key):
                sim = _make_fake_sim()
                sim.clock.hour = role.hour
                life = npclife.NpcLife(sim, sim.w.pois)
                p = actors.Ped()
                p.arch = v.PED_IDS.index(key)
                p.bumps = 1
                chat = life.start_chat(p)
                self.assertEqual(chat.text, VOICES[key].boundary)
                self.assertEqual(len(chat.rows(0, 0)), 5)
                chat.choose(0, 0, 0)
                self.assertIn(VOICES[key].embarrassment, chat.answer()[0])
                self.assertEqual(chat.choose(2, 0, 0), DETAILS[key].suggestion)
                self.assertIn(DETAILS[key].reply, chat.answer()[0])
                self.assertEqual(life.start_chat(p).text, VOICES[key].thanks)
                self.assertLessEqual(len(chat.rows(0, 0)), 5)
                chat.choose(2, 0, 0)
                self.assertEqual(chat.answer(), (VOICES[key].empathy, 0))
                told = set()
                for _ in range(10):
                    chat.choose(0, 0, 0)
                    told.add(chat.answer()[0])
                    chat.choose(2, 0, 0)
                    chat.answer()
                self.assertEqual(told, set(VOICES[key].jokes))
                chat.choose(1, 0, 0)
                self.assertEqual(chat.answer(), (VOICES[key].embarrassment, 0))
                chat.choose(2, 0, 0)
                chat.answer()
                chat.choose(2, 0, 0)
                self.assertIn("не мора", chat.answer()[0])
                state = life.ensure(p)
                self.assertEqual(state.upcoming(1)[0].domain, DETAILS[key].destination)
                task = state.pick_next(role.hour, True, life.rng)
                self.assertIn(DETAILS[key].detour, task.summary)
                self.assertIn(MOTIONS[key].name, task.actions)
                self.assertFalse(state.helped)
                self.assertEqual(len(state.tasks), len({t.tid for t in state.tasks}))

    def test_rigged_tools(self):
        import characterart as ca
        for key, role in ROLES.items():
            with self.subTest(key=key):
                self.assertEqual(heromesh.prop_hands(key), {"-1"})
                for tier in (1, 2, 3):
                    m = heromesh.model(key, tier)
                    self.assertGreater(len(m.faces[False]), len(m.faces[True]))
                    self.assertEqual(m.held_hands, {"-1"})
                for frame in (12, ca.WALK_BASE, ca.PUNCH_BASE):
                    self.assertTrue(heromesh.keeps_props(key, frame))
                for frame in (13, ca.UMB_IDLE, actions.code(actions.STAND, "phone", 8)):
                    self.assertFalse(heromesh.keeps_props(key, frame))
                for mode in (actions.STAND, actions.WALK):
                    for step in (0, 8, 16, 23):
                        frame = actions.code(mode, MOTIONS[key].name, step)
                        self.assertEqual(actions.decode(frame), (mode, MOTIONS[key].name, step))
                        self.assertTrue(heromesh.keeps_props(key, frame))

    def test_every_clip_in_motion(self):
        for key in ROLES:
            arch = v.PED_IDS.index(key)
            for name, modes, _, _ in action_sets.actions_of(key):
                for mode in modes:
                    code = actions.WALK if mode == "w" else actions.STAND
                    frame = actions.code(code, name, 20)
                    self.assertEqual(actions.decode(frame), (code, name, 20))
                    arrays, _ = _job(("ped", arch, 2, frame, 3, 2))
                    self.assertTrue(all(np.isfinite(a).all() for a in arrays), (key, name, mode))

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
