"""Regression tests for procedural NPC life schedules, world behaviors, and interactive day-and-tasks chat."""
import os
import sys
import types
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))

import actions
import actors
import npclife
import vehicles


def _sample_pois():
    cats = [
        ("cafe", "Кафе Бар Корзо"), ("cafe", "Еспресо 242"),
        ("food", "Бурекџилница Златно Жито"), ("food", "Ќебапчилница Стара Чаршија"),
        ("market", "Зелен Пазар"), ("market", "Бит Пазар"),
        ("shop", "Трафика Центар"), ("shop", "Продавница Маало"),
        ("money", "Комерцијална Банка"), ("public", "Општина Центар"),
        ("health", "Аптека Здравје"), ("school", "ОУ Кочо Рацин"),
        ("culture", "Музеј на Град Скопје"), ("sport", "Сала Борис Трајковски"),
        ("play", "Градски Парк"), ("sight", "Камен Мост"),
        ("worship", "Соборна Црква"), ("fuel", "Макпетрол"),
        ("night", "Клуб Станица"), ("hotel", "Хотел Континентал"),
        ("bench", "Клупа покрај кеј"), ("bench", "Клупа во парк"),
    ]
    out = []
    for i, (cat, name) in enumerate(cats):
        out.append((10.0 + i * 8.0, 12.0 + (i % 5) * 6.0, cat, name))
    return out


def _make_fake_sim(pois=None):
    pois = pois if pois is not None else _sample_pois()
    places = types.SimpleNamespace(
        list=[
            ("Центар", 0.0, 0.0, None),
            ("Дебар Маало", 120.0, 40.0, None),
            ("Карпош", -180.0, 60.0, None),
            ("Аеродром", 240.0, -80.0, None),
            ("Кисела Вода", 40.0, -200.0, None),
            ("Ново Лисиче", 320.0, -140.0, None),
        ],
        where=lambda x, y: "Центар",
    )
    transit = types.SimpleNamespace(
        stops=[(25.0, 25.0, 1.0, 0.0, 25.0, 29.0, "Рекорд")],
        queue={},
    )
    w = types.SimpleNamespace(
        pois=pois,
        level=lambda x, y, z: 0.0,
        pedestrian_ground=lambda x, y: True,
    )
    peds = types.SimpleNamespace(
        list=[],
        target=20,
        raining=False,
        _route_to=lambda p, gx, gy, allow_astar=True: [(gx, gy)],
        adopt=lambda p: True,
    )
    traffic = types.SimpleNamespace(
        cars=[],
        adopt=lambda car: True,
    )
    sim = types.SimpleNamespace(
        w=w,
        places=places,
        transit=transit,
        peds=peds,
        traffic=traffic,
        bodies=[],
        gone=set(),
        car=None,
        clock=types.SimpleNamespace(hour=13.0),
        focus=lambda: (0.0, 0.0, 0.0),
    )
    return sim


class NpcLifeGenerationTests(unittest.TestCase):
    def setUp(self):
        self.sim = _make_fake_sim()
        self.life = npclife.NpcLife(self.sim, self.sim.w.pois)

    def test_every_archetype_gets_at_least_100_unique_valid_tasks(self):
        for arch, arch_id in enumerate(vehicles.PED_IDS):
            profile, tasks = npclife.build_profile_and_tasks(1000 + arch, arch, 10.0, 10.0, self.life.index)
            self.assertGreaterEqual(len(tasks), 100, f"{arch_id} got only {len(tasks)} tasks")
            summaries = [t.summary for t in tasks]
            self.assertEqual(len(summaries), len(set(summaries)), f"Duplicate summaries for {arch_id}")
            tids = [t.tid for t in tasks]
            self.assertEqual(len(tids), len(set(tids)), f"Duplicate tids for {arch_id}")
            for t in tasks:
                self.assertTrue(t.target_name, f"Empty target_name for {t}")
                self.assertTrue(t.actions, f"Empty actions for {t}")
                for clip in t.actions:
                    self.assertIn(clip, actions.CLIPS, f"Unknown clip {clip} in {t}")
                if profile["is_kid"]:
                    self.assertFalse(profile["owns_car"])
                    self.assertNotIn(t.domain, ("car_take", "car_check", "night", "money"))
                    self.assertNotIn("smoke", t.actions)

    def test_different_npcs_have_unique_task_lists(self):
        _, t1 = npclife.build_profile_and_tasks(101, 0, 10.0, 10.0, self.life.index)
        _, t2 = npclife.build_profile_and_tasks(102, 0, 10.0, 10.0, self.life.index)
        self.assertNotEqual([t.summary for t in t1[:20]], [t.summary for t in t2[:20]])


class NpcLifeBehaviorTests(unittest.TestCase):
    def setUp(self):
        actions.LIVE.clear()
        self.sim = _make_fake_sim()
        self.life = npclife.NpcLife(self.sim, self.sim.w.pois)

    def tearDown(self):
        actions.LIVE.clear()

    def _ped(self, x=0.0, y=0.0, arch=0):
        p = actors.Ped()
        p.x, p.y, p.arch = x, y, arch
        p.remote = False
        self.sim.peds.list.append(p)
        return p

    def test_bench_sit_and_stand(self):
        p = self._ped(10.0, 10.0)
        st = self.life.ensure(p)
        st.current = npclife.Task(
            tid="t:bench", domain="bench", poi_cat="bench", target_name="Клупа во парк",
            tx=10.5, ty=10.5, summary="да седне на клупа", actions=("yawn",),
            hours=(0, 24), outdoor=True, help_kind="explain", detail="одмор",
        )
        st.goal = (10.5, 10.5)
        st.phase = "travel"
        self.life.update(0.1, lambda *a, **k: None)
        self.assertEqual(st.phase, "bench_sit")
        self.assertIn(p.pose, ("sit", "sit_cross"))
        self.assertTrue(p.act_hold)
        # Expire bench timer -> stands up and advances
        st.timer = 0.05
        self.life.update(0.1, lambda *a, **k: None)
        self.assertIsNone(p.pose)
        self.assertEqual(st.phase, "travel")

    def test_poi_arrival_triggers_action_clip(self):
        p = self._ped(10.0, 12.0)
        st = self.life.ensure(p)
        st.current = npclife.Task(
            tid="t:cafe", domain="cafe", poi_cat="cafe", target_name="Кафе Бар Корзо",
            tx=10.5, ty=12.5, summary="да испие кафе", actions=("drink", "watch"),
            hours=(0, 24), outdoor=False, help_kind="explain", detail="кафе",
        )
        st.goal = (10.5, 12.5)
        st.phase = "travel"
        self.life.update(0.1, lambda *a, **k: None)
        self.assertEqual(st.phase, "poi_act")
        self.assertIn(id(p), actions.LIVE)
        self.assertEqual(actions.LIVE[id(p)].name, "drink")

    def test_bus_stop_arrival_joins_transit_queue(self):
        p = self._ped(25.0, 25.0)
        st = self.life.ensure(p)
        st.current = npclife.Task(
            tid="t:bus", domain="transit", poi_cat="transit", target_name="Рекорд",
            tx=25.0, ty=25.0, summary="да фати ЈСП автобус", actions=("watch",),
            hours=(0, 24), outdoor=True, help_kind="directions", detail="автобус",
        )
        st.stop_idx = 0
        st.goal = (25.0, 25.0)
        st.phase = "travel"
        self.life.update(0.1, lambda *a, **k: None)
        self.assertEqual(p.mode, "queue")
        self.assertIn(p, self.sim.transit.queue[0])

    def test_car_take_boards_parked_car_into_traffic(self):
        p = self._ped(12.0, 12.0, arch=0)
        b = actors.Body(12.0, 12.0, 0.0, kind=0, color=1)
        b.parked_idx = 42
        self.sim.bodies.append(b)
        st = self.life.ensure(p)
        st.profile["is_kid"] = False
        st.current = npclife.Task(
            tid="t:car", domain="car_take", poi_cat="car", target_name="голфот",
            tx=None, ty=None, summary="да си ја земе колата", actions=("look",),
            hours=(0, 24), outdoor=True, help_kind="explain", detail="кола",
        )
        st.phase = "travel"
        self.life._car_cd = 0.0
        # First tick locks onto the parked car
        self.life.update(0.1, lambda *a, **k: None)
        self.assertEqual(st.phase, "car_take")
        # Move right next to door and expire unlock timer
        dx, dy = actors.door_point(b, 0.9)
        p.x, p.y = dx, dy
        st.timer = 0.05
        self.life.update(0.1, lambda *a, **k: None)
        self.assertNotIn(b, self.sim.bodies)
        self.assertIn(42, self.sim.gone)
        self.assertEqual(len(self.sim.traffic.cars), 1)
        self.assertNotIn(p, self.sim.peds.list)

    def test_life_convo_babble_directions_help_and_handoff(self):
        p = self._ped(0.0, 0.0)
        st = self.life.ensure(p)
        st.current = npclife.Task(
            tid="t:dir", domain="sight", poi_cat="sight", target_name="Камен Мост",
            tx=120.0, ty=0.0, summary="да направи селфи кај „Камен Мост“", actions=("selfie",),
            hours=(0, 24), outdoor=True, help_kind="directions", detail="светлото е одлично",
        )
        cv = self.life.start_chat(p)
        self.assertIn("Камен Мост", cv.text)
        # Choice 0: day babble
        self.assertIsNotNone(cv.choose(0, 500, 1))
        reply, _ = cv.answer()
        self.assertIn("Претходно", reply)
        # Choice 1: directions -> computes compass direction & marks helped
        dir_line = cv.choose(1, 500, 1)
        self.assertIn("исток", dir_line)
        self.assertIn("120", dir_line)
        reply, _ = cv.answer()
        self.assertTrue(st.helped)
        self.assertIn("Камен Мост", reply)
        # More tasks -> cycles through 100+ list
        rows = cv.rows(500, 1)
        more_idx = next(i for i, (lab, _) in enumerate(rows) if "листата" in lab)
        cv.choose(more_idx, 500, 1)
        reply, _ = cv.answer()
        self.assertIn("список", reply)
        # Handoff to full convo
        convo_idx = next(i for i, (lab, _) in enumerate(cv.rows(500, 1)) if "помуабетиме" in lab)
        cv.choose(convo_idx, 500, 1)
        cv.answer()
        self.assertTrue(cv.ended)
        self.assertTrue(cv.handoff_to_convo)


if __name__ == "__main__":
    unittest.main()
