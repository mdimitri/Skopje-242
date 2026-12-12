"""Translation, ownership and topology regressions for ambient AI."""
import math
import unittest
from types import SimpleNamespace

from test_traffic_recovery import Body, Ped, Peds, car, road, setup
from actors import _cells_flat, _near_traffic
import crosswalks


class NavigationTests(unittest.TestCase):
    def test_avoidance_width_limit(self):
        t = setup(road(0, 1, (0, 0), (100, 0)))
        t.w._road_surface_height = lambda x, y: 6 if y <= 0 else 20
        self.assertTrue(t._surface_violation((0, .39, 0, 2, 1), False))
        self.assertFalse(t._surface_violation((0, .39, 0, 2, 1), True))
        self.assertTrue(t._surface_violation((0, .41, 0, 2, 1), True))

    def test_discharge_and_signal(self):
        t = setup(road(0, 1, (0, 0), (100, 0)))
        for x in (70, 80, 90):
            car(t, x, 1.4).stuck = 9.
        t._red_rem = lambda *args: 0.0
        t._track_jams(10)
        self.assertFalse(t.clogged)
        t._red_rem = lambda *args: None
        t._track_jams(10)
        self.assertIn(1, t.clogged)
        t.discharged.add(1)
        t._track_jams(3)
        self.assertFalse(t.clogged)

    def test_ownership_halo_reaches_across_narrow_strip(self):
        from shards import Shards
        shards = Shards(3, -15, 15)
        self.assertEqual(shards.ghost_for([-8], [0]), [[], [0], [0]])

    def test_crossing_route_uses_normal(self):
        from unittest.mock import patch
        pd = self.pair(0, 0)
        pd.w = SimpleNamespace(edges=[], pedestrian_ground=lambda *a: True,
                               crossings=crosswalks.CrossingMap([(0, 0, 1, 0, 8)]))
        p = pd.list[0]
        p.e, p.y = -1, -8
        with patch("actors.segment_clear", side_effect=[False, True, True, True, True]):
            self.assertEqual(pd._route_to(p, 0, 8), [(0, -4.6), (0, 0), (0, 4.6), (0, 8)])

    def test_bus_sweep_checks_rear_clearance(self):
        from bake_navigation import fits_bus
        import vehicles
        line = tuple((x, 0) for x in range(10))
        w = SimpleNamespace(_road_surface_height=lambda x, y: 6)
        for kind in (vehicles.BUS, vehicles.ARTIC_BUS):
            self.assertTrue(fits_bus(w, line, kind))
        w._road_surface_height = lambda x, y: 6 if x >= -1 else 20
        self.assertFalse(fits_bus(w, line, vehicles.ARTIC_BUS))

    def test_reverse_to_one_lane(self):
        e = road(0, 1, (0, 0), (100, 0), 10.5, directional_lanes=(2, 1))
        t = setup(e)
        c = car(t, 99.95, 3.5, 1, 7)
        c.lidx = 1
        t._set_lane(c, e)
        t.w.out[1] = []
        for _ in range(2):
            t.update(.05, 70., 0., (), ())
        self.assertEqual((c.d, c.lidx), (-1, 0))

    def test_long_cycle_respects_stop_line_and_visibility(self):
        t = setup(road(0, 1, (0, 0), (180, 0)))
        cars = [car(t, 30 + i * 10, 1.4) for i in range(9)]
        for i, c in enumerate(cars):
            c.stuck, c.cool, c.blk = 6, 1, cars[(i+1) % len(cars)]
        t._red_rem = lambda *args: None
        t._coordinate_jams({})
        self.assertFalse(any(c.ghost for c in cars))
        cars[-1].offscreen = True
        t._red_rem = lambda *args: 0.0
        t._coordinate_jams({})
        self.assertFalse(any(c.ghost for c in cars))
        t._red_rem = lambda *args: None
        t._coordinate_jams({})
        self.assertGreater(cars[-1].ghost, 0)

    def test_crossing_horizon_across_cell_boundaries(self):
        for x in (17, 19, -21):
            b = Body(x + 22, 0., math.pi, 0, 0)
            b.vx = -10.
            near = _near_traffic(_cells_flat([b], 20), x, 0)
            self.assertIn(b, near)
            self.assertFalse(Peds._crossing_clear(x, 0., None, near))

    def pair(self, x, gap):
        pd = Peds.__new__(Peds)
        pd.w, pd.walker = SimpleNamespace(), None
        pd.list = [Ped(), Ped()]
        for p, dx, v in zip(pd.list, (0, gap), (1.4, -1.4)):
            p.x, p.y, p.vx, p.vy, p.mode, p.arch = x + dx, 0., v, 0., "walk", 0
        return pd

    def test_coincident_pair(self):
        pd = self.pair(0, 0)
        pd._separate(1/15, 0, 0)
        a, b = pd.list
        self.assertGreater(math.dist((a.x, a.y), (b.x, b.y)), .35)

    def test_translated_pair(self):
        results = []
        for x in (2.40, 2.49):
            pd = self.pair(x, 2.55)
            results.append(pd._crowd_steer(pd.list[0], 1, 0, pd._build_crowd_grid(0, 0)))
        self.assertNotEqual(results[0], (1, 0))
        self.assertAlmostEqual(abs(results[0][1]), abs(results[1][1]))

    def test_shared_budget_defers_without_blocking_independent_callers(self):
        from unittest.mock import patch
        crosswalks.begin_frame()
        with patch.object(crosswalks, "_remaining", 0), patch.object(crosswalks, "segment_clear", return_value=True):
            self.assertIsNone(crosswalks.walk_path(None, (0, 0), (2, 0), shared=True))
            self.assertEqual(crosswalks.walk_path(None, (0, 0), (2, 0)), [(2, 0)])


if __name__ == "__main__":
    unittest.main()
