"""Cross-system checks for adult spawning and the street cast."""
import random
import unittest

import numpy as np
from test_npclife import _make_fake_sim
import actions
import action_lines
import heromesh
import talk
from street_profiles import DETAILS, MOTIONS, STORIES, VOICES, ROLES as ALL_ROLES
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


class CastTests(unittest.TestCase):
    def test_delivery_settings(self):
        import street_tone
        rng = random.Random(12)
        sim = _make_fake_sim()
        cast = actors.Peds.__new__(actors.Peds)
        cast.sim, cast.rng = sim, rng
        for key in ALL_ROLES:
            unique = set()
            p = actors.Ped()
            p.arch = v.PED_IDS.index(key)
            for sim.lang in range(3):
                for sim.aggro in range(4):
                    with self.subTest(key=key, lang=sim.lang, aggro=sim.aggro):
                        idle = street_tone.lines(key, sim.lang, sim.aggro)
                        bump = street_tone.lines(key, sim.lang, sim.aggro, bump=True)
                        self.assertEqual((len(idle), len(bump)), (4, 2))
                        for text in idle + bump:
                            self.assertLessEqual(len(text), 88)
                            self.assertTrue(talk.allowed(text, 0 if key in v.CHILDREN else sim.lang))
                            self.assertNotIn(text, unique)
                            unique.add(text)
                        p.bumps = 0
                        heard = []
                        cast._bumped(p, actors.Ped(), lambda event, **kw: heard.append(kw["text"]))
                        self.assertIn(heard[0], bump)
                        if key in v.CHILDREN:
                            for _ in range(2):
                                cast._bumped(p, actors.Ped(), lambda event, **kw: heard.append(kw["text"]))
                            self.assertEqual(p.mode, "flee")
                        act = actions.pick(key, True, rng, key in v.RIDERS, sim)
                        self.assertIsNotNone(act)
                        if key in v.RIDERS:
                            self.assertEqual(act.mode, actions.RIDE)
                        if act.line:
                            self.assertTrue(talk.allowed(act.line, sim.lang))
            self.assertEqual(len(unique), 72)

    def test_clip_addresses(self):
        used = set()
        for mode, steps in ((actions.STAND, 24), (actions.WALK, 48), (actions.RIDE, 24)):
            for name in actions.NAMES:
                for step in range(steps):
                    frame = actions.code(mode, name, step)
                    self.assertLess(frame, actions.UMB_FIGHT)
                    self.assertNotIn(frame, used)
                    used.add(frame)
                    self.assertEqual(actions.decode(frame), (mode, name, step))
        personal = [name for key, role in ALL_ROLES.items()
                    for name in (role.gesture, MOTIONS[key].name)]
        self.assertEqual(len(set(personal)), 152)
        self.assertEqual(len({actions.CLIPS[name] for name in personal}), 152)

    def test_population(self):
        self.assertEqual(len(v.PED_IDS), len(set(v.PED_IDS)))
        self.assertLessEqual(v.PED_COUNT, 100)
        self.assertEqual(ALL_ROLES.keys(), STORIES.keys())
        self.assertEqual(set(v.PED_IDS) - {"Ti"}, set(ALL_ROLES))
        self.assertEqual(len(v.WOMEN), 37)
        self.assertEqual(v.PED_COUNT - len(v.CHILDREN) - 1, 74)
        self.assertEqual({v.PED_IDS[i] for i in v.PARKED_ADULTS}, set(ALL_ROLES) - v.RIDERS - v.CHILDREN)
        for indices, weights in [(range(v.PED_COUNT), v.PED_W), (v.WALKERS, v._WALK_WEIGHTS),
                                 (v.PARKED_ADULTS, v._PARKED_WEIGHTS)]:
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
        for key, role in ALL_ROLES.items():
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
                self.assertEqual(actions.LIVE[id(p)].mode, actions.RIDE if key in v.RIDERS else actions.STAND)
                chat = life.start_chat(p)
                self.assertEqual(chat.choose(1, 0, 0), STORIES[key].offer)
                reply, reward = chat.answer()
                self.assertIn(STORIES[key].response, reply)
                if key in v.CHILDREN:
                    self.assertEqual(reward, 0)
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
        jokes = set()
        for key in ALL_ROLES:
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
                self.assertEqual(len(set(VOICES[key].jokes)), 10)
                self.assertFalse(jokes.intersection(VOICES[key].jokes))
                jokes.update(VOICES[key].jokes)
                self.assertTrue(set(VOICES[key].jokes) <= set(talk.STEREO[key]))
                self.assertEqual(bible_lines.bump(key, 0, 0), DETAILS[key].warning)
                ped = actors.Ped()
                ped.arch = v.PED_IDS.index(key)
                self.assertEqual(talk.persona_of(ped, random.Random(8))[1], key)
        self.assertEqual(len(jokes), 760)

    def test_alternative_and_emotional_context(self):
        for key, role in ALL_ROLES.items():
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
        from original_motion import HANDHELD
        for key in set(ROLES) | HANDHELD:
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
        for key in ALL_ROLES:
            arch = v.PED_IDS.index(key)
            for name, modes, _, _ in action_sets.actions_of(key):
                codes = [actions.WALK if mode == "w" else actions.STAND for mode in modes]
                if key in v.RIDERS and name in actions.RIDE_OK:
                    codes.append(actions.RIDE)
                for code in codes:
                    frame = actions.code(code, name, 20)
                    self.assertEqual(actions.decode(frame), (code, name, 20))
                    arrays, _ = _job(("ped", arch, 2, frame, 3, 2))
                    self.assertTrue(all(np.isfinite(a).all() for a in arrays), (key, name, code))

    def test_animation(self):
        self.assertLessEqual(len(actions.NAMES) * actions.STEPS, actions.SPAN)
        for key, role in ALL_ROLES.items():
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
