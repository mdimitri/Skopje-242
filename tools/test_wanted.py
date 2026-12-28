"""Run with python tools/test_wanted.py from the repository root."""
import math
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import actors
import compounds
import projectiles
import wanted
from world import World


class WantedTests(unittest.TestCase):
    def setUp(self):
        world = NS(_in_ring=World._in_ring, ground_y=lambda *a: 0, level=lambda *a: 0, surface=lambda *a: 0, points_near=lambda *a: [])
        sim = self.sim = NS(w=world, mode="foot", walker=actors.Walker(0, 0, 0), car=None, jack=None,
                            peds=NS(list=[]), clock=NS(dark=0), events=[], bodies=[], client=False,
                            shoot_rect=(-50, -50, 50, 50))
        sim.ev = lambda event, **data: sim.events.append((event, data))
        sim.shots = projectiles.Projectiles(sim)
        sim.compounds = compounds.Compounds.__new__(compounds.Compounds)
        sim.compounds.sim, sim.compounds.list, sim.compounds.bust = sim, [], None
        with patch.object(wanted.polpads, "build", return_value=0):
            self.w = wanted.Wanted(sim)
        sim.compounds.rng = self.w.rng
        self.w.active = True

    def test_reported_crime_rate(self):
        w = self.w
        w.crime("theft_police", 0, 0)
        self.assertAlmostEqual(w.heat, 80 * .33)
        self.assertEqual(w.level, 1)
        w.crime("assault_cop", 0, 0, mult=.5)
        self.assertAlmostEqual(w.heat, 80 * .33)
        w._phone(1.)
        self.assertAlmostEqual(w.heat, (80 + 50) * .33)
        self.assertEqual(w.level, 2)
        w.set_level(4)
        self.assertEqual(w.heat, wanted.STAR_HEAT[4])

    def officer(self, x, role="patrol", y=0):
        unit = wanted.Unit(role, None)
        unit.state = "foot"
        self.w.units.append(unit)
        return self.w._make_cop(unit, role, x, y, 0)

    def block(self, level):
        self.w.set_level(level)
        self.sim.walker.vx = 1
        with patch.object(self.w, "_new_body", return_value=NS()):
            self.w._build_block({"w": 13}, 15, 0, 1, 0, self.w._me())
        u = self.w.units[-1]
        for p in u.crew:
            p.w_cd = 0
        return u

    def test_block_arrest_and_cover(self):
        for level in range(3, 7):
            with self.subTest(level=level):
                u = self.block(level)
                self.w._tick_block(u, 0.02, self.w._me())
                runners = [p for p in u.crew if p.w_st == "run"]
                self.assertEqual(len(runners), level - 2)
                self.assertTrue(all(p.v > 0 for p in runners))
                cover = [p for p in u.crew if p.w_st == "hold"]
                self.assertTrue(all((p.x, p.y) == p.w_post for p in cover))
                self.assertEqual([shot[9] for shot in self.sim.shots.list], cover)
                for _ in range(100):
                    self.w._tick_block(u, 0.02, self.w._me())
                    if self.sim.compounds.bust:
                        break
                self.assertIn(self.sim.compounds.bust["g"], runners)
                self.sim.compounds.bust = None
                self.sim.shots.list.clear()
                self.w.units.clear()

    def test_block_stopped_driver_and_return(self):
        for level in (3, 6):
            u = self.block(level)
            self.sim.mode = "car"
            car = self.sim.car = actors.Body(0, 0, 0)
            self.sim.bodies = [car]
            for _ in range(12):
                self.w._tick_block(u, 0.02, self.w._me())
            self.assertTrue(any(p.w_st == "run" for p in u.crew))
            car.vx = 8
            for _ in range(40):
                self.w._tick_block(u, 0.02, self.w._me())
            self.assertTrue(all(p.w_st == "hold" and p.v == 0 for p in u.crew))
            car.vx = 0
            for _ in range(150):
                self.w._tick_block(u, 0.02, self.w._me())
                if self.sim.compounds.bust:
                    break
            self.assertIs(self.sim.compounds.bust["car"], car)
            self.sim.compounds.bust = None
            self.sim.mode = "foot"
            self.w.units.clear()

    def test_block_extracts_from_either_side(self):
        for level in range(3, 7):
            for heading in range(0, 360, 30):
                with self.subTest(level=level, heading=heading):
                    u = self.block(level)
                    self.sim.mode = "car"
                    car = self.sim.car = actors.Body(0, 0, math.radians(heading))
                    self.sim.bodies = [car]
                    for _ in range(180):
                        self.w._tick_block(u, 0.02, self.w._me())
                        if self.sim.compounds.bust:
                            break
                    self.sim.mode = "foot"
                    self.w.units.clear()
                    bust, self.sim.compounds.bust = self.sim.compounds.bust, None
                    self.assertIsNotNone(bust)

    def test_block_radius_and_last_guard(self):
        u = self.block(3)
        self.sim.walker.x = -9
        self.w._tick_block(u, 0.02, self.w._me())
        self.assertTrue(all(p.w_st == "hold" for p in u.crew))
        self.w.set_level(5)
        self.w._tick_block(u, 0.02, self.w._me())
        self.assertTrue(any(p.w_st == "run" for p in u.crew))
        for p in u.crew[:-1]:
            p.down_t = 3
        self.w._tick_block(u, 0.02, self.w._me())
        self.assertEqual(u.crew[-1].w_st, "hold")

    def test_escape_behind_wall_all_levels(self):
        self.sim.w.edges_near = lambda *a: [(0.5, -5, 0.5, 5)]
        self.officer(1)
        for level in range(1, 7):
            self.w.set_level(level)
            self.w.units[0].state = "foot"
            for _ in range(10):
                self.w._sight(0.25, self.w._me())
            self.assertEqual(self.w.state, "search")
            for _ in range(wanted.EVADE_S[level] * 4):
                self.w._sight(0.25, self.w._me())
            self.assertEqual(self.w.level, 0)

    def test_heli_loses_contact_and_reacquires(self):
        self.w.set_level(3)
        b = NS(x=50, y=0, az=30, alive=True, h=0)
        u = wanted.Unit("heli", b)
        self.w.units.append(u)
        me = self.w._me()
        self.w._sight(0.25, me)
        self.assertEqual(self.w.sight_t, 0)
        self.sim.w.buildings = [dict(bb=(1,-2,6,2), ring=[(1,-2),(6,-2),(6,2),(1,2)], h=20)]
        del self.sim.w._heli_bg
        self.w._sight(0.25, me)
        self.assertGreater(self.w.sight_t, 0)
        self.sim.w._heli_bg = {}
        for _ in range(12):
            self.w._sight(0.25, me)
        self.assertEqual(self.w.state, "search")
        b.x = 20
        self.w._sight(0.25, me)
        self.assertEqual((self.w.state, self.w.evade_t), ("pursuit", 0))

    def test_air_only_tracking_gap(self):
        for level in range(3, 7):
            self.w.set_level(level)
            self.w.units = [wanted.Unit("heli", NS(x=12, y=0, az=30, alive=True, h=0))]
            for _ in range(100):
                self.w._sight(0.25, self.w._me())
                if self.w.state == "search":
                    break
            self.assertEqual(self.w.state, "search")
            self.sim.walker.x = 150
            for _ in range(30):
                self.w._sight(0.25, self.w._me())
            self.assertEqual(self.w.last_seen, (0, 0))
            self.w.clear("evaded")
            self.sim.walker.x = 0

    def test_arrest_checks_cover_and_height(self):
        self.w.set_level(1)
        p = self.officer(1)
        self.sim.w.edges_near = lambda *a: [(0.5, -5, 0.5, 5)]
        self.assertFalse(self.w._bust(p))
        self.sim.w.edges_near = lambda *a: []
        self.sim.walker.az = 6
        self.assertFalse(self.w._bust(p))
        self.sim.walker.az = 0
        self.assertTrue(self.w._bust(p))
        self.sim.wanted, self.sim.stats, self.sim.money = self.w, {}, 100
        self.sim.compounds._bust_crime_counts = {}
        self.sim.compounds.w = self.sim.w
        self.sim.walker.push_out = lambda w: None
        for _ in range(100):
            self.sim.compounds._tick_bust(0.1)
            if self.sim.compounds.bust is None:
                break
        self.assertEqual(self.sim.stats["busted"], 1)
        self.assertEqual(self.w.level, 0)
        self.w.crime("theft_police", 0, 0)
        self.assertEqual(self.w.level, 0)

    def test_army_stopped_driver_and_incoming_round(self):
        self.w.set_level(6)
        self.sim.mode = "car"
        car = self.sim.car = actors.Body(0, 0, 0)
        x, y = actors.door_point(car, 0.75)
        p = self.officer(x, "army", y)
        car.vx = 5
        self.w._cop_tick(p.w_unit, p, 0.01, self.w._me())
        self.assertIsNone(self.sim.compounds.bust)
        car.vx = 0
        self.sim.shots.fire(0, 0, 0, "bullet", 7, 30, src=p)
        self.w._cop_tick(p.w_unit, p, 0.01, self.w._me())
        self.assertIs(self.sim.compounds.bust["car"], car)
        self.sim.shots.update(0.1)
        self.assertFalse(self.sim.shots.list)

    def test_fire_escalation(self):
        p = self.officer(25)
        for level in range(1, 7):
            self.w.set_level(level)
            p.w_cd = 0
            self.w._cop_tick(p.w_unit, p, 0.01, self.w._me())
            self.assertEqual(bool(self.sim.shots.list), level >= 3)
            self.sim.shots.list.clear()

    def test_surplus_crew_dismissal(self):
        self.w.set_level(1)
        for i in range(4):
            self.officer(i)
        self.w._manage(0.1, self.w._me())
        self.assertEqual(self.w._count("patrol"), 2)

    @patch.object(wanted.polpads, "update")
    def test_new_batches_and_ownership(self, _):
        self.sim.mode = "car"
        cars = [actors.Body(0, 0, 0), actors.Body(1, 0, 0)]
        with patch.object(self.w, "crime") as crime:
            for car in cars + cars:
                self.sim.car = car
                self.sim.events.clear()
                self.sim.ev("stolen", body=car)
                self.w._update(0.01)
            self.assertEqual(crime.call_count, 2)

    def test_level_speed_linear_and_level1_slow_walk(self):
        for role in ("patrol", "van", "army", "block"):
            for rush, armed in ((False, False), (True, False), (False, True)):
                speeds = [wanted.foot_speed(lvl, role, rush=rush, armed_aim=armed) for lvl in range(1, 7)]
                self.assertAlmostEqual(speeds[0], wanted.SLOW_WALK_SPEED, places=6)
                expected6 = wanted.FOOT_SPEED[role] * (1.96 if rush else (0.8 if armed else 1.0))
                self.assertAlmostEqual(speeds[-1], expected6, places=6)
                diffs = [speeds[i + 1] - speeds[i] for i in range(5)]
                for d in diffs:
                    self.assertAlmostEqual(d, diffs[0], places=6)
        self.w.set_level(1)
        p = self.officer(8)
        p.w_say = 0.0
        self.sim.events.clear()
        self.w._cop_tick(p.w_unit, p, 0.05, self.w._me())
        self.assertAlmostEqual(p.v, wanted.SLOW_WALK_SPEED, places=5)
        shouts = [d["text"] for k, d in self.sim.events if k == "shout"]
        self.assertTrue(shouts and shouts[0] in wanted.SHOUT["surrender"])

    def test_fat_cop_skins_by_level(self):
        import characterart
        self.w.set_level(1)
        cops1 = [self.officer(10 + i) for i in range(12)]
        self.assertTrue(all(p.shirt in characterart.FAT_COP_TONES for p in cops1))
        self.w.set_level(6)
        cops6 = [self.officer(10 + i) for i in range(12)]
        self.assertTrue(all(p.shirt in (0, 1, 2) for p in cops6))
        soldiers = [self.officer(10 + i, role="army") for i in range(6)]
        self.assertTrue(all(p.shirt in (0, 1, 2) for p in soldiers))

    def test_fat_cop_meshes_all_tiers(self):
        import characterart
        import heromesh
        import numpy as np
        import vehicles
        base_arr, _ = characterart.mesh(vehicles.COP, 0, 12, 0, 3, with_normals=True)
        base_verts = base_arr[0]
        base_belly = base_verts[(base_verts[:, 1] > 0.65) & (base_verts[:, 1] < 1.05) & (np.abs(base_verts[:, 2]) < 0.15)]
        for tone in characterart.FAT_COP_TONES:
            for tier in (1, 2, 3):
                arr, _ = characterart.mesh(vehicles.COP, tone, characterart.STROLL_BASE, 0, tier, with_normals=True)
                v, uv, col, nrm = arr
                self.assertTrue(np.isfinite(v).all() and np.isfinite(nrm).all())
                self.assertEqual(len(v), len(uv))
                self.assertEqual(len(v), len(col))
                if tier == 3:
                    idle_v = characterart.mesh(vehicles.COP, tone, 12, 0, 3, with_normals=True)[0][0]
                    belly = idle_v[(idle_v[:, 1] > 0.65) & (idle_v[:, 1] < 1.05) & (np.abs(idle_v[:, 2]) < 0.15)]
                    self.assertGreater(float(belly[:, 0].max()), float(base_belly[:, 0].max()) + 0.08)
                    lf = heromesh.LiveFace("Pandur", 0, characterart.STROLL_BASE, 3, v)
                    self.assertIsNotNone(lf)


if __name__ == "__main__":
    unittest.main()
