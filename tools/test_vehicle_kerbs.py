"""Headless regression checks for impact-directed poles and raised-pavement driving."""
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import actors
import vehicles
from world import World


class VehicleKerbTests(unittest.TestCase):
    def test_sidewalk_acceleration_is_reduced_but_top_speed_is_unchanged(self):
        road = SimpleNamespace(kerb=lambda *_: False, surface=lambda *_: 3, hilly=False)
        pavement = SimpleNamespace(kerb=lambda *_: True, surface=lambda *_: 3, hilly=False)
        on_road, on_pavement = actors.Body(0, 0, 0, 1), actors.Body(0, 0, 0, 1)
        actors.drive(on_road, 1.0, 0.0, False, 0.01, road)
        actors.drive(on_pavement, 1.0, 0.0, False, 0.01, pavement)
        self.assertLess(on_pavement.speed, on_road.speed)

        top = min(vehicles.PERF[1][0], vehicles.MAX_ROAD_SPEED)
        on_road.vx = on_pavement.vx = top
        actors.drive(on_road, 1.0, 0.0, False, 0.05, road)
        actors.drive(on_pavement, 1.0, 0.0, False, 0.05, pavement)
        self.assertAlmostEqual(on_road.speed, top, places=3)
        self.assertAlmostEqual(on_pavement.speed, top, places=3)

    def test_new_curb_contact_drops_speed_and_hops_without_continuous_drag(self):
        world = SimpleNamespace(KERB_H=0.16, G=9.81, road_surface_tiles=True,
                                ground_y=lambda *_: 0.0, level=lambda *_a, **_k: 0.0,
                                kerb=lambda x, _y: x > 0.0, wet=lambda *_: False)
        parked = actors.Body(0, 0, 0, 1)
        actors.settle(parked, world, 0.05)
        parked.vx = 5.0
        actors.settle(parked, world, 0.05)
        self.assertEqual(parked.vz, 0.0)

        body = actors.Body(0, 0, 0, 1)
        body.vx = 10.0
        events = []

        def emit(kind, **data):
            events.append((kind, data))

        actors.settle(body, world, 0.05, emit)
        speed_after_contact = body.speed
        self.assertLess(speed_after_contact, 10.0)
        self.assertGreater(body.vz, 0.0)
        self.assertIn("kerb", [kind for kind, _ in events])

        for _ in range(12):
            actors.settle(body, world, 0.05, emit)
        self.assertAlmostEqual(body.speed, speed_after_contact)

        body.vz = 0.0
        body.air = False
        world.kerb = lambda x, _y: x < 0.0  # same number of wheels, opposite side of the car
        actors.settle(body, world, 0.05, emit)
        self.assertLess(body.speed, speed_after_contact)

    def test_static_pole_collision_passes_the_strike_direction(self):
        body = actors.Body(0, 0, 0, 1)
        body.vx = 10.0
        radius = actors.CIRC[body.kind][1]
        pole = (actors.offsets(body.kind)[-1] + radius * 0.5, 0.0, 0.1, -1.0, 7.0)
        points = [pole]
        directions = []

        def break_point(_point, direction):
            directions.append(direction)
            points.clear()

        world = SimpleNamespace(ground_y=lambda *_: 0.0, edges_near=lambda *_: (),
                                points_near=lambda *_: points, solid_posts=set(), break_point=break_point)
        events = actors.collide_static(body, world)

        self.assertTrue(any(event[0] == "break" for event in events))
        self.assertTrue(directions)
        self.assertGreater(directions[0][0], 0.9)
        self.assertAlmostEqual(directions[0][1], 0.0)

    def test_world_stores_and_syncs_normalized_post_direction(self):
        world = World.__new__(World)
        world.cg = 16.0
        point = (1.0, 1.0, 0.1, -1.0, 7.0)
        world.pgrid = {(0, 0): [point]}
        world.broken = []
        world.broken_ver = 0
        world.hide_extra = {}
        world.broken_extra = []
        world.mp_out = []
        world.ground_y = lambda *_: 0.0

        world.break_point(point, (0.0, 4.0))

        self.assertEqual(world.broken[-1][4], "post")
        self.assertEqual(world.broken[-1][6:], (0.0, 1.0))
        self.assertEqual(world.mp_out[-1], (1.0, 1.0, 0.0, 1.0))


if __name__ == "__main__":
    unittest.main()
