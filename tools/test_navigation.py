"""Translation, ownership and topology regressions for ambient AI."""
import unittest
from types import SimpleNamespace

from test_traffic_recovery import car, road, setup


class NavigationTests(unittest.TestCase):
    def test_ownership_halo_reaches_across_narrow_strip(self):
        from shards import Shards
        shards = Shards(3, -15, 15)
        self.assertEqual(shards.ghost_for([-8], [0]), [[], [0], [0]])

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


if __name__ == "__main__":
    unittest.main()
