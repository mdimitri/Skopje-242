"""Headless regression scenarios for the ambient traffic update."""
import math
import random
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from actors import (HERO, STEER_SENS, STEER_TWITCH_CUT, Body, Car, Ped, Peds, Sim, Traffic, Walker,
                    _corners, _sat, drive, parts, tow, turn_radius_factor)
import vehicles
from driving import fastest_route, movement_lanes, turn_angle, turn_indicator, turn_lanes
from vehicles import ARTIC_BUS, ARTIC_HINGE, ARTIC_JACK, ARTIC_REAR_AXLE, BUS, DIMS, IDS
from world import World


def road(a, b, start, end, width=7.2, ow=False, **tags):
    length = math.dist(start, end)
    return dict(a=a, b=b, pts=(start, end), cum=(0.0, length), len=length,
                drive=True, ow=ow, w=width, bridge=False, cls="residential", speed=12.0, **tags)


def setup(*edges, signals=()):
    out, nodes = {}, set()
    for i, e in enumerate(edges):
        nodes.update((e["a"], e["b"]))
        out.setdefault(e["a"], []).append((i, 1))
        if not e["ow"]:
            out.setdefault(e["b"], []).append((i, -1))
    world = SimpleNamespace(edges=list(edges), out=out,
                            main=nodes, hilly=False, drive_cells={}, sg=50.0, signals=signals,
                            level=lambda *_, **_kw: 0.0)
    world.edge_point = World.edge_point.__get__(world)
    return Traffic(world, random.Random(13), target=0)


def car(traffic, x, y, direction=1, speed=0.0):
    c = Car()
    c.kind, c.color, c.e, c.d, c.pace, c.v = 0, 0, 0, direction, 1.0, speed
    c.s = x if direction == 1 else traffic.w.edges[0]["len"] - x
    traffic._set_lane(c, traffic.w.edges[0])
    c.x, c.y, c.h = x, y, 0.0 if direction == 1 else math.pi
    traffic.cars.append(c)
    return c


def approach(traffic, ei, s, move, direction=1):
    c = car(traffic, 0.0, 0.0, direction)
    c.e, c.s, c.nxt = ei, s, move
    traffic._set_lane(c, traffic.w.edges[ei])
    c.x, c.y, c.h = traffic._place(c)
    c.turn = turn_angle(traffic.w.edges, (ei, direction), move)
    return c


class TrafficRecoveryTest(unittest.TestCase):
    def test_tunnel_asphalt_respects_narrowing(self):
        import paving
        import zlib
        tunnel = road(0, 1, (5, 10), (55, 10), 8, True, tunnel=True, taper=((30, 3), None))
        w = setup(tunnel).w
        w.road_surface_tiles = {(0, 0): zlib.compress(bytes([20])*360000)}
        w.surf, w.hgt = bytes(1), None
        paving.lay(w, [])
        self.assertEqual(World._road_surface_height(w, 6, 13.5), 20)
        self.assertEqual(World._road_surface_height(w, 45, 13.5), 6)

    def test_car_crosses_both_tunnel_portals_without_using_the_sidewalk(self):
        import paving
        import zlib
        tr = setup(road(0, 1, (5, 10), (40, 10), 9.75, True, lanes=3),
                   road(1, 2, (40, 10), (90, 10), 9.75, True, lanes=3, tunnel=True),
                   road(2, 3, (90, 10), (140, 10), 9.75, True, lanes=3))
        w = tr.w
        tile = bytearray([20]) * 360000
        for row in range(10, 30):
            tile[row*600:row*600+80] = bytes([6])*80
            # A half-metre seam at the first mouth, as on Goce Delčev.
            tile[row*600+79:row*600+180] = bytes(101)
            tile[row*600+180:row*600+280] = bytes([6])*100
        w.road_surface_tiles = {(0, 0): zlib.compress(tile)}
        w.surf, w.hgt = bytes(1), None
        w._road_surface_height = World._road_surface_height.__get__(w)
        paving.lay(w, [])
        self.assertEqual(w._road_surface_height(39.75, 10), 6)
        self.assertEqual(w._road_surface_height(40.5, 15.5), 20)
        for lane in range(3):
            c = approach(tr, 0, 25, (1, 1))
            c.v, c.lidx = 8.0, lane
            tr._set_lane(c, w.edges[0])
            c.x, c.y, c.h = tr._place(c)
            for _ in range(300):
                tr.update(.05, 65, 10, (), ())
                self.assertIn(c, tr.cars)
                self.assertEqual(c.rev, 0)
                if c.e == 2 and c.s > 5:
                    break
            self.assertGreater(c.x, 95)
            tr.cars.clear()

    def test_residential_kerb_rows_and_diagonal_pass(self):
        import kerbparking
        edge = road(0,1,(0,0),(300,0),7.,i=0)
        tr = setup(edge)
        w = tr.w
        w.parked = [(47.,4.6,0.,0,0)]
        w.bus_stops = [(145.,4.,1.,0.,145.,3.)]
        w.buildings = [{"bb":(0,12,300,18),"ring":[(0,12),(300,12),(300,18),(0,18)],"h":10}]
        w.edge_point = lambda e,s:(s,0.,1.,0.)
        w.kerb = lambda x,y:3.5<abs(y)<6.5
        w._asphalt = lambda x,y:abs(y)<3.5
        w.edges_near = lambda *a:[(81.,3.,81.,9.)]
        w.points_near = lambda *a:[(94.,4.5,.4)]
        w.surface = w.th = lambda x,y:0
        w.on_zebra = lambda x,y:110<x<119
        w.on_island = lambda x,y:False
        places = kerbparking.generate(w)
        self.assertEqual(places,kerbparking.generate(w))
        self.assertTrue(any(q[2]==0 for q in places))
        boxes = [kerbparking.footprint(w.parked[0])]
        angled = []
        for q in places:
            x,y,c,s,l,r = box = kerbparking.footprint(q)
            self.assertTrue(12<=x<=288 and y>3.5 and abs(x-145)>16)
            self.assertFalse(any(kerbparking.overlaps(box,other) for other in boxes))
            self.assertTrue(kerbparking.clear(w,box))
            boxes.append(box)
            if s>.4 and y-l*s-r*c<3.5:
                self.assertAlmostEqual(y-3.5,.5*(l*s+r*c))
                angled.append(q)
        self.assertTrue(angled)
        _,y,h,col,kind = angled[0]
        blocker = Body(80.,y,h,kind,col)
        tr = setup(edge)
        driver = car(tr,40.,1.75,1,10.)
        self.step(tr,4,(blocker,))
        self.assertLess(driver.y,1.58)
        self.step(tr,9,(blocker,))
        self.assertGreater(driver.x,91.)
        self.assertAlmostEqual(driver.avoid,0.,delta=.1)

    def test_scooter_rack_avoids_the_side_road_past_a_bus_stop(self):
        from rentals import Rentals
        w = SimpleNamespace(bus_stops=[(0, 0, 1, 0)], pedestrian_ground=lambda x, y: x < 5,
                            on_zebra=lambda x, y: False)
        sim = SimpleNamespace(w=w)
        spots = Rentals(sim).spots
        self.assertEqual(len(spots), 2)
        self.assertTrue(all(x < 0 for x, y, h in spots))
        w.on_zebra = lambda x, y: x < 0
        self.assertFalse(Rentals(sim).spots)

    def test_slow_turn_checks_the_kerb_between_steering_probes(self):
        for cls in ("service", "tertiary_link"):
            e = road(0, 1, (0, 0), (12, 0), 4.2)
            e["cls"] = cls
            tr = setup(e)
            c = car(tr, 0., 0., speed=2.)
            tr._surface_room = lambda c, x, y, h, avoiding: not (.46 < x < .55 and abs(y) < .02)
            angle = tr._surface_steer(c, 0., .55, 2.4, 1., .5, 0.)
            self.assertNotEqual(angle, 0.)

    def step(self, traffic, seconds, bodies=()):
        reversing = set()
        for _ in range(round(seconds * 20)):
            traffic.update(0.05, 70.0, 0.0, bodies, ())
            reversing.update(c for c in traffic.cars if c.rev > 0)
            actors = [*traffic.cars, *bodies]
            for i, a in enumerate(actors):
                for b in actors[i + 1:]:
                    for pa in parts(a):
                        for pb in parts(b):
                            hit = _sat(_corners(*pa), pa[2], _corners(*pb), pb[2])
                            self.assertIsNone(hit, (a.x, a.y, b.x, b.y))
        return reversing

    def test_clear_gap_accelerates_traffic_by_half_again(self):
        tr = setup(road(0, 1, (0, 0), (200, 0)))
        driver = car(tr, 50.0, 1.8)
        tr.update(0.05, 70.0, 0.0, (), ())
        acceleration = min(3.2, vehicles.PERF[driver.kind][1] * 0.4)
        self.assertAlmostEqual(driver.v, 1.5 * acceleration * 0.05)

    def test_stopped_car_moves_into_a_safe_half_car_pocket(self):
        tr = setup(road(0, 1, (0, 0), (300, 0), width=9.0, ow=True, lanes=2))
        driver = car(tr, 40.0, 1.8)
        car(tr, 46.8, 1.8)
        before = driver.x
        tr.update(0.05, 70.0, 0.0, (), ())
        self.assertGreater(driver.x, before)
        self.assertGreater(driver.v, 0.0)
        self.assertLessEqual(driver.v, 2.2)

    def test_pocket_creep_does_not_override_a_red_stop(self):
        tr = setup(road(0, 1, (0, 0), (300, 0), width=9.0, ow=True, lanes=2))
        driver = car(tr, 40.0, 1.8)
        car(tr, 46.8, 1.8)
        tr.signals = SimpleNamespace(by_edge={(0, 1): 0}, stopd={(0, 1): 254.2}, state_of=lambda *_: 2)
        before = driver.x
        tr.update(0.05, 70.0, 0.0, (), ())
        self.assertLess(driver.x - before, 0.1)

    def test_unsignalized_junction_claim_is_limited_to_one_and_a_half_car_lengths(self):
        for end in ((100, 0), (20, 100)):
            with self.subTest(end=end):
                tr = setup(road(0, 1, (0, 0), (20, 0), ow=True, lanes=2),
                           road(1, 2, (20, 0), end, ow=True, lanes=2))
                c = approach(tr, 0, 20.0, (1, 1))
                slots = [((1, 1, 0), 50.0)]
                path = tr._claim_path(c, slots)
                length = sum(math.dist(a, b) for a, b in zip(path, path[1:]))
                movement = tr._movement_path(c, slots)
                movement_length = sum(math.dist(a, b) for a, b in zip(movement, movement[1:]))
                self.assertLessEqual(length, 1.5 * DIMS[c.kind][0] + 0.05)
                self.assertGreater(movement_length, length)

    def test_green_with_blocked_exit_holds_before_crossing_and_then_clears(self):
        tr = setup(road(0, 1, (0, 0), (100, 0), ow=True, lanes=1),
                   road(2, 1, (100, -65), (100, 0), ow=True, lanes=1),
                   road(1, 3, (100, 0), (210, 0), ow=True, lanes=1))
        tr.signals = SimpleNamespace(by_edge={(0, 1): 0}, stopd={(0, 1): 20.0},
                                     stop_for=lambda *_: False, state_of=lambda *_: 0)
        driver = approach(tr, 0, 67.0, (2, 1))
        blocker = Body(108.0, 0.0, 0.0, 0, 0)
        self.step(tr, 4.0, (blocker,))
        self.assertLess(driver.x + DIMS[0][0] / 2, 80.0)
        for _ in range(140):
            self.step(tr, 0.05)
            if 80.0 < driver.x < 110.0:
                self.assertGreater(driver.v, 0.3)
        self.assertEqual(driver.e, 2)

    def test_tanker_waits_before_junction_when_next_signal_stop_overlaps_exit(self):
        tr = setup(road(0, 1, (0, 0), (100, 0), width=13, ow=True),
                   road(2, 1, (100, -60), (100, 0), width=10, ow=True),
                   road(1, 3, (100, 0), (122, 0), width=13, ow=True),
                   road(3, 4, (122, 0), (134, 0), width=13, ow=True))
        red = [True]
        tr.signals = SimpleNamespace(by_edge={(3, 1): 0}, stopd={(3, 1): 11.6},
                                     stop_for=lambda *_: red[0],
                                     state_of=lambda edge, end: (2 if red[0] else 0) if edge == 3 else None)
        c = approach(tr, 0, 85.5, (2, 1))
        c.kind = vehicles.TANKER
        c.nx2 = [((3, 1), 0.0)]
        tr.update(0.05, 100, 0, (), ())
        self.assertIn(c, tr._blocked_exits)
        red[0] = False
        tr.update(0.05, 100, 0, (), ())
        self.assertNotIn(c, tr._blocked_exits)

    def test_straight_car_goes_before_earlier_arriving_opposing_left_turn(self):
        tr = setup(road(0, 1, (0, 0), (100, 0), ow=True, lanes=1),
                   road(2, 1, (175, 0), (100, 0), ow=True, lanes=1),
                   road(1, 3, (100, 0), (210, 0), ow=True, lanes=1),
                   road(1, 4, (100, 0), (100, 65), ow=True, lanes=1))
        turning = approach(tr, 1, 64.0, (3, 1))
        straight = approach(tr, 0, 89.0, (2, 1))
        turning.arr, straight.arr = -1.0, 0.0
        self.step(tr, 0.05)
        self.assertIn(straight, tr.exit_claims)
        self.assertNotIn(turning, tr.exit_claims)

    def test_braking_car_is_not_predicted_to_clear_the_junction_exit(self):
        tr = setup(road(0, 1, (0, 0), (100, 0), ow=True),
                   road(1, 2, (100, 0), (210, 0), ow=True))
        driver = approach(tr, 0, 88.0, (1, 1))
        lead = car(tr, 105.0, 0.0, speed=5.0)
        lead.e, lead.s, lead.braking = 1, 5.0, True
        tr.update(0.05, 100.0, 0.0, (), ())
        self.assertTrue(tr._exit_blocked(driver, 3.0))

    def test_through_car_does_not_stop_again_when_signal_plane_is_upstream_of_short_edge(self):
        tr = setup(road(0, 1, (90, 0), (100, 0), ow=True, lanes=1),
                   road(2, 1, (100, -65), (100, 0), ow=True, lanes=1),
                   road(1, 3, (100, 0), (210, 0), ow=True, lanes=1))
        tr.signals = SimpleNamespace(by_edge={(0, 1): 0}, stopd={(0, 1): 13.0},
                                     stop_for=lambda *_: False, state_of=lambda *_: 0)
        tr._reserve_exits = lambda _: None  # delayed reservation after crossing an upstream signal plane
        driver = approach(tr, 0, 0.0, (2, 1))
        driver.v = 4.0
        for _ in range(80):
            self.step(tr, 0.05)
            self.assertGreater(driver.v, 0.3)
        self.assertEqual(driver.e, 2)

    def test_turning_lanes_follow_all_marked_arrows(self):
        edge = road(0, 1, (0, 0), (100, 0), 10.5, ow=True, lanes=3,
                    turn=("through;left|through;left;right|through;right", ""))
        tr = setup(edge, road(1, 2, (100, 0), (100, -50), ow=True),
                   road(1, 3, (100, 0), (100, 50), ow=True))
        self.assertEqual(movement_lanes(tr.w, (0, 1), (1, 1), -math.pi / 2), [0, 1])
        self.assertEqual(movement_lanes(tr.w, (0, 1), (2, 1), math.pi / 2), [1, 2])
        edge["turn"] = ("", "")
        self.assertEqual(movement_lanes(tr.w, (0, 1), (1, 1), -math.pi / 2), [0])
        self.assertEqual(movement_lanes(tr.w, (0, 1), (2, 1), math.pi / 2), [2])

    def test_parallel_marked_turns_keep_their_lanes(self):
        for angle, end, markings in ((-math.pi / 2, (100, -50), "left|left|through"),
                                     (math.pi / 2, (100, 50), "through|right|right")):
            edge = road(0, 1, (0, 0), (100, 0), 10.5, ow=True, lanes=3, turn=(markings, ""))
            tr = setup(edge, road(1, 2, (100, 0), end, 7.0, ow=True, lanes=2))
            for lane in movement_lanes(tr.w, (0, 1), (1, 1), angle):
                c = approach(tr, 0, 30.0, (1, 1))
                c.lidx, c.lcd, c.turn = lane, 0.0, angle
                c.lane = tr.lanes_of(edge)[lane]
                tr._lane_for_turn(c, edge, 70.0, 0.05)
                self.assertEqual(c.lidx, lane)
                expected = lane if angle < 0 else lane - 1
                self.assertEqual(tr._exit_lane(c, edge, tr.w.edges[1]), expected)

    def test_two_cars_complete_parallel_turns_without_merging_or_colliding(self):
        for end, markings, lanes in (((100, -100), "left|left|through", (0, 1)),
                                      ((100, 100), "through|right|right", (1, 2))):
            incoming = road(0, 1, (0, 0), (100, 0), 10.5, ow=True, lanes=3, turn=(markings, ""))
            outgoing = road(1, 2, (100, 0), end, 7.0, ow=True, lanes=2)
            tr = setup(incoming, outgoing)
            drivers = []
            for lane in lanes:
                c = approach(tr, 0, 65.0, (1, 1))
                c.lidx, c.v = lane, 5.0
                tr._set_lane(c, incoming)
                c.x, c.y, c.h = tr._place(c)
                drivers.append(c)
            for _ in range(160):
                self.step(tr, 0.05)              # checks actual vehicle boxes every frame
                for c in drivers:
                    self.assertGreater(c.v, 0.5)
                    for section in parts(c):
                        for x, y in _corners(*section):
                            approach_or_box = x <= 103.5 and abs(y) <= 5.25
                            exit_lane = abs(x - 100) <= 3.5 and y * end[1] >= 0
                            self.assertTrue(approach_or_box or exit_lane, (x, y))
            self.assertEqual([c.e for c in drivers], [1, 1])
            self.assertEqual([c.lidx for c in drivers], [0, 1])
            self.assertTrue(all(c.s > 20.0 for c in drivers))

    def test_pedestrian_reconnects_behind_a_dead_sidewalk(self):
        edge = road(0, 1, (0, 0), (150, 0))
        tr = setup(edge)
        tr.w.pedestrian_ground = lambda x, y: x < 50
        tr.w.on_island = lambda *_: False
        tr.w.edges_near = lambda *_: ()
        crowd = Peds(tr.w, random.Random(1), target=0)
        p = Ped()
        p.e, p.s, p.d, p.side = 0, 50.0, 1, 1
        p.x, p.y = 49.9, 4.6
        self.assertTrue(crowd._recover_walk_route(p, edge))
        self.assertEqual(p.d, -1)
        self.assertLess(p.walk_route[-1][0], 49.0)

    def test_visible_traffic_is_retained_past_the_normal_despawn_radius(self):
        tr = setup(road(0, 1, (0, 0), (900, 0)))
        driver = car(tr, 520.0, 1.8, speed=5.0)
        tr.sim = SimpleNamespace(view_rect=(-10, -20, 640, 20))
        tr.update(0.05, 0.0, 0.0, (), ())
        self.assertIn(driver, tr.cars)
        self.assertGreater(driver.x, 520.0)

    def test_pedestrian_sees_a_turn_before_entering_the_straight_collision_corridor(self):
        tr = setup(road(0, 1, (0, 0), (150, 0)))
        tr.w.surface = lambda *_: 3
        tr.w.kerb = lambda *_: False
        driver = car(tr, 60, 0, speed=5.0)
        driver.str = 0.5
        crowd = Peds(tr.w, random.Random(1), target=0)
        p = Ped()
        p.x, p.y, p.gz = 63.0, 2.5, 0.0
        self.assertIsNone(crowd._traffic_danger(p, (driver,)))
        crowd.traffic_forecasts = tr.turn_forecasts((driver,))
        self.assertLess(crowd._traffic_danger(p, (driver,))[0], 1.4)

    def test_coordinator_assigns_one_retreat_to_a_head_on_pair(self):
        tr = setup(road(0, 1, (0, 0), (180, 0)))
        east = car(tr, 80.0, 0.0)
        west = car(tr, 85.0, 0.0, -1)
        tr.update(0.05, 80, 0, (), ())
        east.v = west.v = 0.0
        east.stuck = west.stuck = 4.0
        east.blk, west.blk = west, east
        tr._coordinate_jams({(0, 1): [east], (0, -1): [west]})
        self.assertEqual(sum(c.rev > 0 for c in (east, west)), 1)

    def test_coordinator_switches_to_a_clear_legal_approach_lane(self):
        tr = setup(road(0, 1, (0, 0), (150, 0), 7.2, ow=True, lanes=2),
                   road(1, 2, (150, 0), (230, 0), 7.2, ow=True, lanes=2))
        driver = approach(tr, 0, 90, (1, 1))
        first = approach(tr, 0, 98, (1, 1))
        tr.update(0.05, 90, 0, (), ())
        driver.v = first.v = 0.0
        driver.stuck = first.stuck = 4.0
        driver.blk = first
        tr._coordinate_jams({(0, 1): [driver, first]})
        self.assertNotEqual(driver.lidx, first.lidx)
        self.assertEqual(driver.nxt, (1, 1))

    def test_reverse_direction_coordinator_uses_travel_progress_for_gaps(self):
        tr = setup(road(0, 1, (0, 0), (180, 0), 14.0, lanes=4, directional_lanes=(2, 2)),
                   road(0, 2, (0, 0), (-80, 0), 7.0, ow=True, lanes=2))
        driver = approach(tr, 0, 130.0, (1, 1), direction=-1)
        leader = approach(tr, 0, 140.0, (1, 1), direction=-1)
        driver.lidx, leader.lidx = 0, 0
        driver.v = leader.v = 0.0
        tr._lane_room = lambda *_args, **_kwargs: True
        tr._exit_blocked = lambda *_args, **_kwargs: False
        tr._coordinate_jams({(0, -1): [driver, leader]})
        self.assertEqual(driver.lidx, 1)

        tr = setup(road(0, 1, (0, 0), (180, 0), 14.0, lanes=4, directional_lanes=(2, 2)),
                   road(0, 2, (0, 0), (-80, 0), 7.0, ow=True, lanes=2))
        driver = approach(tr, 0, 130.0, (1, 1), direction=-1)
        leader = approach(tr, 0, 140.0, (1, 1), direction=-1)
        follower = approach(tr, 0, 125.0, (1, 1), direction=-1)
        driver.lidx, leader.lidx, follower.lidx = 0, 0, 1
        driver.v = leader.v = follower.v = 0.0
        tr._lane_room = lambda *_args, **_kwargs: True
        tr._exit_blocked = lambda *_args, **_kwargs: False
        tr._coordinate_jams({(0, -1): [driver, leader, follower]})
        self.assertEqual(driver.lidx, 0)

    def test_speed_allowance_tops_out_at_ten_percent(self):
        tr = setup(road(0, 1, (0, 0), (250, 0)))
        driver = car(tr, 55.0, 1.8, speed=12.0)
        driver.pace = 1.4
        self.step(tr, 4)
        self.assertAlmostEqual(driver.v, 12.0 * 1.1)

    def test_slip_road_replaces_main_right_turn_and_center_continues(self):
        edges = [
            road(0, 1, (-60, 0), (0, 0), 9, True, lanes=3, turn=("through|none|through;right", "")),
            road(1, 2, (0, 0), (20, 0), 9, True, lanes=3),
            road(2, 3, (20, 0), (20, 28), ow=True),
            road(1, 4, (0, 0), (12, 9), ow=True),
            road(4, 3, (12, 9), (20, 28), ow=True),
            road(2, 5, (20, 0), (120, 0), ow=True),
            road(3, 6, (20, 28), (20, 75), ow=True),
        ]
        edges[3]["cls"] = edges[4]["cls"] = "tertiary_link"
        tr = setup(*edges)
        self.assertEqual(movement_lanes(tr.w, (1, 1), (2, 1), math.pi / 2), [])
        self.assertEqual(movement_lanes(tr.w, (0, 1), (3, 1), turn_angle(edges, (0, 1), (3, 1))), [2])
        self.assertEqual(fastest_route(tr.w, 1, 6, (20, 75), incoming=(0, 1)), ((3, 1), (4, 1), (6, 1)))
        c = approach(tr, 0, 43.0, (3, 1))
        c.lidx = 1
        tr._set_lane(c, edges[0])
        c.x, c.y, c.h = tr._place(c)
        self.assertEqual(tr._choose(c, 0, 1)[0], [(1, 1)])
        self.step(tr, 8)
        self.assertIn(c.e, (1, 5))

    def test_gradual_duplicate_right_turn_uses_the_slip(self):
        edges = [
            road(0, 1, (-60, 0), (0, 0), ow=True),
            road(1, 2, (0, 0), (14, 5), ow=True),
            road(2, 3, (14, 5), (26, 15), ow=True),
            road(3, 4, (26, 15), (33, 30), ow=True),
            road(1, 5, (0, 0), (10, 12), ow=True),
            road(5, 4, (10, 12), (33, 30), ow=True),
            road(4, 6, (33, 30), (40, 70), ow=True),
        ]
        edges[4]["cls"] = edges[5]["cls"] = "tertiary_link"
        tr = setup(*edges)
        for i in range(3):
            self.assertLess(turn_angle(edges, (i, 1), (i + 1, 1)), 0.5)
        self.assertEqual(fastest_route(tr.w, 1, 6, (40, 70), incoming=(0, 1)), ((4, 1), (5, 1), (6, 1)))

    def test_junction_complex_counts_the_turns_in_a_loop(self):
        edges = [
            road(0, 1, (-30, 0), (0, 0), ow=True),
            road(1, 2, (0, 0), (0, -8), ow=True),
            road(2, 3, (0, -8), (-8, -8), ow=True),
            road(3, 4, (-8, -8), (-8, 2), ow=True),
            road(4, 5, (-8, 2), (25, 2), ow=True),
        ]
        tr = setup(*edges)
        tr.internal_links.update({1: 1, 2: 1, 3: 1})
        slots = [((i, 1, 0), edges[i]["len"]) for i in range(1, 5)]
        self.assertGreater(tr._complex_movement((0, 1), slots, 1)[1], tr.UTURN)

    def test_shallow_right_slip_uses_outer_lane(self):
        edges = [road(0, 1, (-60, 0), (0, 0), 9, True, lanes=3),
                 road(1, 2, (0, 0), (80, 0), 9, True, lanes=3),
                 road(1, 3, (0, 0), (60, 6), 4, True, lanes=1)]
        edges[2]["cls"] = "tertiary_link"
        tr = setup(*edges)
        angle = turn_angle(edges, (0, 1), (2, 1))
        self.assertLess(angle, 0.2)
        self.assertEqual(movement_lanes(tr.w, (0, 1), (2, 1), angle), [2])

    def test_shallow_slip_blocks_the_duplicate_right_turn(self):
        edges = [road(0, 1, (-60, 0), (0, 0), 9, True, lanes=2),
                 road(1, 2, (0, 0), (12, -3), 9, True, lanes=2),
                 road(2, 4, (12, -3), (15, 25), 9, True, lanes=2),
                 road(1, 3, (0, 0), (10, 1), 4, True, lanes=1),
                 road(3, 4, (10, 1), (15, 25), 4, True, lanes=1),
                 road(4, 5, (15, 25), (15, 80), 9, True, lanes=2)]
        edges[3]["cls"] = edges[4]["cls"] = "tertiary_link"
        tr = setup(*edges)
        self.assertLess(turn_angle(edges, (0, 1), (3, 1)), 0.2)
        self.assertEqual(movement_lanes(tr.w, (1, 1), (2, 1),
                                        turn_angle(edges, (1, 1), (2, 1))), [])

    def test_no_lane_change_starts_inside_a_junction(self):
        edges = [road(0, 1, (-60, 0), (0, 0), 14, ow=True, lanes=2),
                 road(1, 2, (0, 0), (120, 0), 14, ow=True, lanes=2),
                 road(2, 3, (120, 0), (120, 60), ow=True, lanes=1)]
        tr = setup(*edges)
        tr.junctions[1] = 8.0
        tr.ph, tr.hash = {}, {}
        c = approach(tr, 1, 4.0, (2, 1))
        c.lidx, c.lcd = 0, 0.0
        tr._set_lane(c, edges[1])
        tr._lane_for_turn(c, edges[1], 116.0, 0.05)
        self.assertEqual(c.lidx, 0)                            # just out of the box: it stays in its lane
        c.s, c.lcd = 40.0, 0.0
        tr._lane_for_turn(c, edges[1], 80.0, 0.05)
        self.assertEqual(c.lidx, 1)                            # further on it moves over for the right turn

    def test_left_turn_lanes_do_not_cross_straight_lanes(self):
        e = road(0, 1, (-60, 0), (0, 0), 10.5, True, lanes=3, turn=("left|through|through;right", ""))
        self.assertEqual(turn_lanes(e, 1, 0.0), [1, 2])
        self.assertEqual(turn_lanes(e, 1, 1.5), [2])
        e = road(0, 1, (-60, 0), (0, 0), 10.5, True, lanes=3, turn=("left|through|right", ""))
        self.assertEqual(turn_lanes(e, 1, 0.0), [1])
        e["turn"] = ("through|left|through", "")
        tr = setup(e, road(1, 2, (0, 0), (0, -60), ow=True))
        self.assertEqual(movement_lanes(tr.w, (0, 1), (1, 1), -math.pi / 2), [])

    def test_straight_traffic_leaves_shared_left_lane_for_turning(self):
        e = road(0, 1, (-60, 0), (0, 0), 10.5, True, lanes=3, turn=("left;through|through|right", ""))
        straight = road(1, 2, (0, 0), (60, 0), ow=True)
        left = road(1, 3, (0, 0), (0, -60), ow=True)
        right = road(1, 4, (0, 0), (0, 60), ow=True)
        tr = setup(e, straight, left, right)
        self.assertEqual(movement_lanes(tr.w, (0, 1), (1, 1), 0.0), [1])
        self.assertEqual(movement_lanes(tr.w, (0, 1), (2, 1), -math.pi / 2), [0])
        tr = setup(e, straight)
        self.assertIn(0, movement_lanes(tr.w, (0, 1), (1, 1), 0.0))

    def test_dead_end_uturn_starts_before_node_from_leftmost_lane(self):
        e = road(0, 1, (0, 0), (100, 0), 12, lanes=4)
        tr = setup(e)
        c = approach(tr, 0, 58.0, (0, -1))
        c.lidx = 1
        tr._set_lane(c, e)
        c.x, c.y, c.h = tr._place(c)
        first_turn = None
        for _ in range(260):
            tr.update(0.05, 75.0, 0.0, (), ())
            if c.turnaround and first_turn is None:
                first_turn = (c.lidx, c.turnaround[0], c.turnaround[3])
            if c.d == -1:
                break
        self.assertIsNotNone(first_turn)
        self.assertEqual(first_turn[0], 0)
        self.assertLess(first_turn[1], 98.0)
        self.assertLess(first_turn[2], 0.0)
        self.assertEqual(c.d, -1)

    def test_major_junction_replans_a_uturn_to_the_forward_exit(self):
        tr = setup(road(0, 1, (0, 0), (80, 0), width=14),
                   road(1, 2, (80, 0), (160, 0), width=14, ow=True),
                   road(1, 3, (80, 0), (80, 60), width=10, ow=True))
        c = approach(tr, 0, 57, (0, -1))
        tr.update(0.05, 72, 0, (), ())
        self.assertLessEqual(abs(c.turn), tr.UTURN)
        self.assertNotEqual(c.nxt, (0, -1))

    def test_boulevard_intersection_never_falls_back_to_a_uturn(self):
        incoming = road(0, 1, (0, 0), (60, 0), width=9.0, lanes=2, turn=("through|through", ""))
        tr = setup(incoming, road(2, 1, (60, -60), (60, 0), ow=True, lanes=1),
                   road(3, 1, (80, 0), (60, 0), ow=True, lanes=1))
        c = approach(tr, 0, 50.0, (0, -1))
        self.assertTrue(tr._uturn_forbidden(incoming, 1, 1))
        self.assertIsNone(tr._choose(c, 0, 1))

    def test_preplanned_boulevard_uturn_is_replaced_before_entering(self):
        incoming = road(0, 1, (0, 0), (60, 0), width=9.0, lanes=2)
        tr = setup(incoming, road(1, 2, (60, 0), (100, 0), ow=True),
                   road(3, 1, (60, -60), (60, 0), ow=True))
        c = approach(tr, 0, 59.0, (0, -1))
        self.assertTrue(tr._next_edge(c))
        self.assertEqual((c.e, c.d), (1, 1))

    def test_unsignalized_boulevard_cluster_takes_exit_instead_of_circling(self):
        tr = setup(
            road(9, 0, (-10, 0), (0, 0), width=9.0, ow=True, lanes=2),
            road(0, 1, (0, 0), (10, 0), width=9.0, ow=True, lanes=2),
            road(1, 2, (10, 0), (10, 10), width=9.0, ow=True, lanes=2),
            road(2, 3, (10, 10), (0, 10), width=9.0, ow=True, lanes=2),
            road(3, 0, (0, 10), (0, 0), width=9.0, ow=True, lanes=2),
            road(0, 10, (0, 0), (-10, -10), width=9.0, ow=True, lanes=2),
            road(1, 11, (10, 0), (0, -10), width=9.0, ow=True, lanes=2),
            road(1, 12, (10, 0), (20, 0), width=9.0, ow=True, lanes=2),
            road(2, 13, (10, 10), (20, 0), width=9.0, ow=True, lanes=2),
            road(3, 14, (0, 10), (10, 20), width=9.0, ow=True, lanes=2),
        )
        c = approach(tr, 0, 5.0, (0, -1))
        tr._pick(c)
        self.assertEqual(c.nxt, (1, 1))
        self.assertEqual(c.nx2, [((7, 1), 0.0)])
        self.assertEqual(set(tr.turn_regions), {0, 1, 2, 3})

    def test_junction_route_rejects_reversal_on_final_exit(self):
        tr = setup(road(0, 1, (-40, 0), (0, 0), width=9, ow=True, lanes=2),
                   road(1, 2, (0, 0), (0, 10), width=9, ow=True, lanes=2),
                   road(2, 3, (0, 10), (-50, 10), width=9, ow=True, lanes=2),
                   road(2, 4, (0, 10), (0, 60), width=9, ow=True, lanes=2))
        tr.turn_regions = {1: 1, 2: 1}
        tr.turn_links = {1: 1}
        c = approach(tr, 0, 30, (1, 1))
        route = tr._complex_route(c, 0, 1, [(1, 1)])
        self.assertEqual([move for move, _ in route], [(1, 1), (3, 1)])
        tr.w.out[2] = [(2, 1)]
        self.assertEqual(tr._complex_route(c, 0, 1, [(1, 1)]), [])

    def test_junction_gap_steering_requires_the_entire_car_on_the_road(self):
        tr = setup(road(0, 1, (0, 0), (100, 0), width=7, ow=True))
        c = car(tr, 50.0, 0.0)
        tr.w.surface = lambda x, y: 3 if abs(y) <= 3.5 else 0
        tr.w.kerb = lambda x, y: abs(y) > 3.2
        self.assertTrue(tr._road_clear(c, 50, 0, 0))
        self.assertFalse(tr._road_clear(c, 50, 3.0, 0))
        tr.w.surface = lambda x, y: 2
        tr.w.kerb = lambda x, y: False
        self.assertTrue(tr._road_clear(c, 50, 0, 0))

    def test_junction_recovery_does_not_reverse_the_claimed_route(self):
        edges = [road(0, 1, (-40, 0), (0, 0), width=7, ow=True),
                 road(1, 2, (0, 0), (0, 10), width=7, ow=True),
                 road(2, 3, (0, 10), (-50, 10), width=7, ow=True),
                 road(2, 4, (0, 10), (0, 60), width=7, ow=True)]
        tr = setup(*edges)
        tr.internal_links[1] = tr.junction_complex[2] = 1
        c = approach(tr, 1, 8, (3, 1))
        c.stuck = 2
        tr.exit_claims[c] = ((0, 1), 2, [((1, 1, 0), 10)], 100)
        tr._choose = lambda *_: ([(2, 1)], [math.pi / 2], 0)
        tr._exit_complete = lambda *_: True
        tr._exit_blocked = lambda *_: False
        tr._path_clear = lambda *_a, **_kw: True
        tr._clear_blocked_corner(c, edges[1], 2)
        self.assertEqual(c.nxt, (3, 1))

    def test_closed_boulevard_cluster_does_not_fall_back_to_a_loop(self):
        tr = setup(
            road(9, 0, (-10, 0), (0, 0), width=9.0, ow=True, lanes=2),
            road(0, 1, (0, 0), (10, 0), width=9.0, ow=True, lanes=2),
            road(1, 2, (10, 0), (10, 10), width=9.0, ow=True, lanes=2),
            road(2, 3, (10, 10), (0, 10), width=9.0, ow=True, lanes=2),
            road(3, 0, (0, 10), (0, 0), width=9.0, ow=True, lanes=2),
            road(0, 10, (0, 0), (-10, -10), width=9.0, ow=True, lanes=2),
            road(1, 11, (10, 0), (0, -10), width=9.0, ow=True, lanes=2),
            road(2, 13, (10, 10), (20, 0), width=9.0, ow=True, lanes=2),
            road(3, 14, (0, 10), (10, 20), width=9.0, ow=True, lanes=2),
        )
        c = approach(tr, 0, 5.0, (0, -1))
        tr._pick(c)
        self.assertIsNone(c.nxt)

    def test_blocked_corner_can_clear_via_a_short_exit_connector(self):
        e = road(0, 1, (0, 0), (10, 0), ow=True)
        tr = setup(e, road(1, 2, (10, 0), (10, -30), ow=True),
                   road(1, 3, (10, 0), (14, 0), ow=True), road(3, 4, (14, 0), (60, 0), ow=True))
        tr.internal_links[0] = tr.junction_complex[1] = 1
        tr.ph = {}
        c = approach(tr, 0, 6.0, (1, 1))
        c.stuck = 2.0
        tr.occ[(1, 1, 0)] = [(0.0, 0.0, False)]
        following = Car()
        tr.exit_claims[following] = ((9, 1), 1, [((0, 1, 0), 10), ((2, 1, 0), 4)], 10)
        tr._clear_blocked_corner(c, e, 1)
        self.assertEqual(c.nxt, (2, 1))
        self.assertEqual(c.nx2, [((3, 1), 0.0)])
        self.assertTrue(tr._exit_complete(c, tr._exit_slots(c)))

    def test_junction_recovery_uses_a_legal_move_when_the_turn_lane_is_unavailable(self):
        incoming = road(0, 1, (-40, 0), (0, 0), ow=True, lanes=2, turn=("left|through", ""))
        tr = setup(incoming, road(1, 2, (0, 0), (40, 0), 7.2, ow=True, lanes=2),
                   road(1, 3, (0, 0), (0, -40), 7.2, ow=True, lanes=2))
        c = approach(tr, 0, 32.0, (1, 1))
        c.lidx = 0
        tr._set_lane(c, incoming)
        c.x, c.y, c.h = tr._place(c)
        c.turn, c.stuck = 0.0, 1.0
        tr.ph = {}
        tr._lane_room = lambda *_args, **_kwargs: False
        tr._clear_blocked_corner(c, incoming, 1)
        self.assertEqual(c.nxt, (2, 1))
        self.assertAlmostEqual(abs(c.turn), math.pi / 2)

    def test_junction_zone_includes_the_start_of_a_short_connector(self):
        tr = setup(road(0, 1, (-40, 0), (0, 0), ow=True),
                   road(1, 2, (0, 0), (30, 0), ow=True),
                   road(1, 3, (0, 0), (0, -30), ow=True))
        c = approach(tr, 1, 0.5, (2, 1))
        self.assertEqual(tr._junction_zone(c, tr.w.edges[1]), 1)

    def test_short_connector_can_dodge_a_blocker_before_four_metres(self):
        incoming = road(0, 1, (0, 0), (80, 0), 7.2, ow=True, lanes=2)
        tr = setup(incoming, road(1, 2, (80, 0), (150, 0), 7.2, ow=True, lanes=2),
                   road(3, 4, (80, -40), (80, 40), 7.2, ow=True, lanes=2))
        c = approach(tr, 0, 2.0, (1, 1))
        blocker = Car()
        blocker.e, blocker.d, blocker.v = 2, 1, 0.0
        tr._lane_room = lambda *_args, **_kwargs: True
        tr._untangle(c, tr.w.edges[c.e], 1.5, blocker, 0.05, 3.0)
        self.assertNotEqual(c.shift, 0.0)

    def test_blocked_corner_can_retreat_without_reversing_into_an_obstacle(self):
        e = road(0, 1, (0, 0), (16, 0), ow=True)
        tr = setup(e)
        tr.w.surface, tr.w.kerb = lambda *_: 3, lambda *_: False
        tr.ph = {}
        c = car(tr, 8.0, 0.0)
        obstacle = Body(4, 0, 0, 0, 0)
        tr.hash = {(0, 0): [(4.0, 0.0, 0.9, 2.0, obstacle, 0.0, 0.0)]}
        self.assertFalse(tr._retreat_in_box(c))
        tr.hash.clear()
        c.shift, c.avoid, c.yld = 0.8, -1.2, 0.6
        self.assertTrue(tr._retreat_in_box(c))
        self.assertEqual((c.shift, c.avoid, c.yld), (0.0, 0.0, 0.0))
        for _ in range(23):
            tr._back_up(c, e, 2.5, 0.05)
        self.assertLess(c.x, 5.6)
        self.assertFalse(c.rev_box)
        self.assertEqual(c.h, 0.0)

    def test_car_swerves_round_the_obstacle_after_backing_off_it(self):
        e = road(0, 1, (0, 0), (120, 0), width=9.0, ow=True, lanes=2)
        tr = setup(e)
        tr.w.surface, tr.w.kerb = lambda *_: 3, lambda *_: False
        tr.ph = {}
        c = car(tr, 40.0, 0.0)
        c.lane = 0.0
        obstacle = Body(46, 0.0, 0, 0, 0)
        tr.hash = {}
        tr.hash[(2, 0)] = [(46.0, 0.0, 0.9, 2.0, obstacle, 0.0, 0.0)]
        c.rev = 0.02
        tr._back_up(c, e, 2.5, 0.05)
        self.assertEqual(c.rev, 0.0)
        self.assertTrue(c.shift != 0.0, "no sideways line chosen after reversing")
        self.assertGreaterEqual(abs(c.shift), 1.2)
        self.step(tr, 14.0, (obstacle,))                      # and it drives round it without touching it again
        self.assertGreater(c.x, 52.0)

    def test_crash_survivor_keeps_damage_and_honks(self):
        tr = setup(road(0, 1, (0, 0), (150, 0)))
        c = car(tr, 53.0, 0.0)
        ram = Body(50, 0, 0, 0, 0)
        ram.vx = 8.0
        sim = Sim.__new__(Sim)
        sim.traffic, sim.rng, sim.events = tr, random.Random(2), []
        sim.bodies = [ram]
        sim.peds = SimpleNamespace(eject=lambda *_a, **_kw: Ped(), list=[])
        pokes = []
        def poke(vehicle, attr, value):
            pokes.append(attr)
            setattr(vehicle, attr, value)
        sim.tproc = SimpleNamespace(poke=poke)
        Sim._traffic_crashes(sim)
        self.assertIn(c, tr.cars)
        self.assertGreater(c.health, 50)
        self.assertLess(c.health, 100)
        self.assertEqual(tr.make_body(c).health, c.health)
        self.assertIn("health", pokes)
        self.assertEqual([name for name, _ in sim.events].count("horn"), 1)
        c.x, c.health, ram.x, ram.vx = 53.0, 50.0 + 6.0 * 3.4 / 1.33 * Body.ARMOR, 50.0, 8.0
        Sim._traffic_crashes(sim)
        self.assertNotIn(c, tr.cars)
        self.assertAlmostEqual(sim.bodies[-1].health, 50.0)
        self.assertEqual([name for name, _ in sim.events].count("horn"), 1)

    def test_wrong_lane_head_on_clears(self):
        for first in (1, -1):
            with self.subTest(first=first):
                tr = setup(road(0, 1, (0, 0), (150, 0)))
                encroaching = car(tr, 59.0, -1.8)
                oncoming = car(tr, 64.4, -1.8, -1)
                if first == -1:
                    tr.cars.reverse()
                self.step(tr, 7)
                self.assertGreater(encroaching.x, oncoming.x + 10.0)
                self.assertGreater(encroaching.y, 0.8)
                self.assertLess(oncoming.y, -0.8)

    def test_bumper_to_bumper_head_on_uses_reverse(self):
        tr = setup(road(0, 1, (0, 0), (200, 0), 5.6))
        east = car(tr, 79.0, -0.2)
        west = car(tr, 79.0 + DIMS[0][0] + 0.08, 0.2, -1)
        self.assertTrue(self.step(tr, 10))
        self.assertGreater(east.x, west.x + 10)
        self.assertGreater(east.y, 0.8)
        self.assertLess(west.y, -0.8)

    def test_head_on_queue_backs_up_from_the_rear(self):
        tr = setup(road(0, 1, (0, 0), (200, 0), 5.6))
        east = car(tr, 79.0, -0.2)
        follower = car(tr, east.x - DIMS[0][0] - 0.35, east.y)
        west = car(tr, east.x + DIMS[0][0] + 0.08, 0.2, -1)
        self.assertIn(follower, self.step(tr, 12))
        self.assertGreater(east.x, west.x + 10.0)

    def test_free_lane_goes_around_stationary_car(self):
        tr = setup(road(0, 1, (0, 0), (150, 0), 14.0, directional_lanes=(2, 2)))
        driver = car(tr, 51.0, 1.75)
        blocker = Body(57.0, 1.75, 0.0, 0, 0)
        self.step(tr, 13, (blocker,))
        self.assertGreater(driver.x, blocker.x + 8.0)

    def test_driver_borrows_empty_opposing_lane_and_returns(self):
        tr = setup(road(0, 1, (0, 0), (180, 0), 5.6))
        driver = car(tr, 51.0, 1.4)
        blocker = Body(57.0, 1.4, 0.0, 0, 0)
        self.step(tr, 8, (blocker,))
        self.assertLess(driver.y, 0.0)
        self.step(tr, 9, (blocker,))
        self.assertGreater(driver.x, blocker.x + 10.0)
        self.assertGreater(driver.y, 0.8)

    def test_approaching_car_swerves_round_a_wreck_across_the_line(self):
        tr = setup(road(0, 1, (0, 0), (300, 0), 6.6))
        driver = car(tr, 20.0, 1.6, 1, 12.0)
        wreck = Body(110.0, 1.2, 0.0, 0, 0)
        self.step(tr, 17, (wreck,))
        self.assertGreater(driver.x, wreck.x + 6.0)
        self.assertEqual(driver.rev, 0)

    def test_driver_considers_a_stopped_traffic_car_for_swerving(self):
        tr = setup(road(0, 1, (0, 0), (180, 0), 5.6))
        driver = car(tr, 51.0, 1.4)
        blocker = car(tr, 59.0, 1.4)
        tr.update(0.05, 70.0, 0.0, (), ())
        driver.stuck, blocker.stuck, blocker.v = 0.0, 3.0, 0.0
        tr._courtesy(driver, tr.w.edges[0], 10.0, [], {}, 0.1)
        self.assertLess(driver.avoid, 0.0)

    def test_overtaker_waits_for_oncoming_car_then_passes(self):
        tr = setup(road(0, 1, (0, 0), (400, 0), 6.6))
        driver = car(tr, 20.0, 1.6, 1, 10.0)
        oncoming = car(tr, 330.0, -1.6, -1, 12.0)
        wreck = Body(110.0, 1.2, 0.0, 0, 0)
        self.step(tr, 8, (wreck,))
        self.assertLess(driver.x, wreck.x)
        self.step(tr, 30, (wreck,))
        self.assertGreater(driver.x, wreck.x + 6.0)

    def test_borrowing_checks_oncoming_traffic_beyond_the_merge(self):
        e = road(0, 1, (0, 0), (150, 0))
        tr = setup(e)
        driver = car(tr, 48.0, 1.8)
        other = car(tr, 86.0, -1.8, -1, 10.0)
        tr.update(0.05, 70.0, 0.0, (), ())
        self.assertFalse(tr._lane_room(driver, e, -1.8, 38.0, opposing=True))
        tr.cars.remove(other)
        tr.update(0.05, 70.0, 0.0, (), ())
        self.assertTrue(tr._lane_room(driver, e, -1.8, 38.0, opposing=True))

    def test_clear_wide_road_allows_turnaround(self):
        e = road(0, 1, (0, 0), (150, 0), 10.0)
        tr = setup(e)
        driver = car(tr, 70.0, 2.5)
        tr.update(0.05, 70.0, 0.0, (), ())
        self.assertTrue(tr._start_turnaround(driver, e, 2.5))
        self.step(tr, 5)
        self.assertEqual(driver.d, -1)
        self.assertLess(driver.x, 70.0)
        self.assertLess(driver.y, -1.5)

    def test_blocked_exit_changes_route_and_drops_unreachable_goal(self):
        incoming = road(0, 1, (0, 0), (100, 0))
        tr = setup(incoming)
        tr.w.edges.extend((road(1, 2, (100, 0), (175, 0)),
                           road(1, 3, (100, 0), (100, 70))))
        tr.w.main.update((2, 3))
        tr.w.out.update({1: [(0, -1), (1, 1), (2, 1)], 2: [(1, -1)], 3: [(2, -1)]})
        tr.junctions[1] = 3.6
        driver = car(tr, 88.0, 1.8)
        driver.nxt, driver.stuck, driver.goal = (1, 1), 8.0, (2, (175, 0))
        tr.occ[(1, 1, 0)] = [(3.0, 0.0, False)]
        tr._review_turn(driver, incoming, 1, 12.0)
        self.assertEqual(driver.nxt, (2, 1))
        self.assertIsNone(driver.goal)

    def test_red_queue_does_not_start_a_recovery_maneuver(self):
        tr = setup(road(0, 1, (0, 0), (150, 0)))
        tr.signals = SimpleNamespace(state_of=lambda *_: 2, stopd={(0, 1): 10.0})
        driver = car(tr, 120.0, 1.8)
        driver.stuck = 20.0
        blocker = Body(125.0, 1.8, 0.0, 0, 0)
        self.assertFalse(self.step(tr, 8, (blocker,)))
        self.assertLess(driver.x, 134.0)
        self.assertEqual(driver.shift, 0.0)
        self.assertIsNone(driver.turnaround)

    def test_unsignalized_merge_rechecks_a_moving_gap_until_entry(self):
        tr = setup(road(0, 1, (0, 0), (100, 0), ow=True, lanes=1),
                   road(2, 1, (0, 20), (100, 0), ow=True, lanes=1),
                   road(1, 3, (100, 0), (220, 0), ow=True, lanes=1))
        joining = approach(tr, 1, 85.0, (2, 1))
        joining.v = 5.0
        lead = car(tr, 106.0, 0.0, speed=8.0)
        lead.e, lead.s = 2, 6.0
        lead.x, lead.y, lead.h = tr._place(lead)
        self.step(tr, 0.05)
        self.assertIn(joining, tr.exit_claims)
        self.assertGreater(joining.v, 0)
        lead.v = 0.0
        self.step(tr, 0.05)
        self.assertNotIn(joining, tr.exit_claims)
        self.assertIn(joining, tr._blocked_exits)
        self.step(tr, 5.0)
        self.assertEqual(joining.e, 2)
        self.assertGreater(lead.s, joining.s)

    def test_short_merge_claims_coordinate_without_reserving_the_full_path(self):
        tr = setup(road(0, 1, (0, 0), (100, 0), ow=True, lanes=1),
                   road(2, 1, (100, 75), (100, 0), ow=True, lanes=1),
                   road(1, 3, (100, 0), (105, 0), ow=True, lanes=1),
                   road(3, 4, (105, 0), (230, 0), ow=True, lanes=1))
        a = approach(tr, 0, 89.0, (2, 1))
        b = approach(tr, 1, 64.0, (2, 1))
        a.nx2 = b.nx2 = [((3, 1), 0.0)]
        blocker = Body(108.0, 0.0, 0.0, 0, 0)
        self.step(tr, 1.5, (blocker,))
        self.assertEqual((a.s, b.s), (89.0, 64.0))
        self.assertFalse(tr.exit_claims)
        self.step(tr, 0.05)
        self.assertEqual(len(tr.exit_claims), 2)
        for car_, (_, _, slots, _) in tr.exit_claims.items():
            path = tr._claim_path(car_, slots)
            length = sum(math.dist(start, end) for start, end in zip(path, path[1:]))
            self.assertLessEqual(length, 1.5 * DIMS[car_.kind][0] + 0.05)
        self.step(tr, 10.0)
        self.assertEqual((a.e, b.e), (3, 3))

    def test_follower_on_previous_link_does_not_hold_leader_in_junction(self):
        tr = setup(road(0, 1, (0, 0), (96, 0), ow=True, lanes=1),
                   road(1, 2, (96, 0), (100, 0), ow=True, lanes=1),
                   road(3, 2, (100, -60), (100, 0), ow=True, lanes=1),
                   road(2, 4, (100, 0), (190, 0), ow=True, lanes=1))
        leader = approach(tr, 1, 1.2, (3, 1))
        follower = approach(tr, 0, 91.3, (1, 1))
        self.step(tr, 8)
        self.assertEqual((leader.e, follower.e), (3, 3))

    def test_stationary_priority_traffic_upstream_of_line_leaves_a_gap(self):
        tr = setup(road(0, 1, (0, 0), (100, 0), ow=True, lanes=1),
                   road(2, 1, (100, -80), (100, 0), ow=True, lanes=1),
                   road(1, 3, (100, 0), (190, 0), ow=True, lanes=1))
        tr.w.edges[1]["cls"] = "primary"
        waiting = approach(tr, 1, 58.0, (2, 1))
        ready = approach(tr, 0, 89.0, (2, 1))
        self.step(tr, 0.05)
        self.assertIn(ready, tr.exit_claims)
        self.assertNotIn(waiting, tr.exit_claims)

    def test_curb_pass_requires_a_right_sidewalk_and_uses_partial_width(self):
        for sides, obstacle_y, may_pass in (((False, True), -0.65, True),
                                             ((False, False), -0.65, False),
                                             ((True, False), 0.65, False)):
            e = road(0, 1, (0, 0), (100, 0), width=3.5, ow=True, sidewalk_sides=sides)
            tr = setup(e)
            driver = car(tr, 40.0, 0.0)
            driver.stuck = 3.0
            width = vehicles.HALF_W[driver.kind]
            obstacle = (45.0, obstacle_y, 0.7, 1.5, 0.0, None)
            tr._courtesy(driver, e, 8.0, (), {(2, int(obstacle_y // 16)): [obstacle]}, 1.0)
            if may_pass:
                self.assertGreater(driver.avoid, 0.0)
            else:
                self.assertEqual(driver.avoid, 0.0)
            self.assertLessEqual(max(0.0, driver.avoid + width - e["w"] / 2), 1.4 * width)

    def test_parked_obstacle_before_red_can_be_passed(self):
        tr = setup(road(0, 1, (0, 0), (150, 0), 14.0, directional_lanes=(2, 2)))
        tr.signals = SimpleNamespace(state_of=lambda *_: 2, stopd={(0, 1): 10.0})
        driver = car(tr, 80.0, 1.75)
        blocker = Body(86.0, 1.75, 0.0, 0, 0)
        self.step(tr, 25, (blocker,))
        self.assertGreater(driver.x, 130.0)
        self.assertLess(driver.x, 140.0)
        self.assertAlmostEqual(driver.v, 0.0)

    def test_car_clears_reserved_connector_through_second_junction(self):
        tr = setup(road(0, 1, (0, 0), (100, 0), ow=True, lanes=1),
                   road(2, 1, (100, 75), (100, 0), ow=True, lanes=1),
                   road(1, 3, (100, 0), (105, 0), ow=True, lanes=1),
                   road(3, 4, (105, 0), (230, 0), ow=True, lanes=1),
                   road(5, 3, (105, -65), (105, 0), ow=True, lanes=1))
        driver = approach(tr, 0, 89.0, (2, 1))
        driver.nx2 = [((3, 1), 0.0)]
        longest_pause = paused = 0
        for _ in range(130):
            tr.update(0.05, 70.0, 0.0, (), ())
            paused = paused + 1 if driver.e == 2 and driver.v < 0.3 else 0
            longest_pause = max(longest_pause, paused)
        self.assertEqual(driver.e, 3)
        self.assertLess(longest_pause, 4)

    def test_divided_intersection_reserves_past_its_whole_median(self):
        tr = setup(road(0, 1, (0, 0), (100, 0), width=14, ow=True, lanes=1),
                   road(2, 1, (100, 70), (100, 0), ow=True, lanes=1),
                   road(1, 3, (100, 0), (116, 0), width=14, ow=True, lanes=1),
                   road(3, 4, (116, 0), (230, 0), ow=True, lanes=1),
                   road(5, 3, (116, -70), (116, 0), ow=True, lanes=1),
                   signals=((1,), (3,)))
        driver = approach(tr, 0, 89.0, (2, 1))
        driver.nx2 = [((3, 1), 0.0)]
        self.assertIn(2, tr.internal_links)
        blocker = Body(121.0, 0.0, 0.0, 0, 0)
        self.step(tr, 2.0, (blocker,))
        self.assertEqual(driver.e, 0)
        self.assertAlmostEqual(driver.s, 88.875, delta=0.15)
        self.step(tr, 7.0)
        self.assertEqual(driver.e, 3)

    def test_red_stop_line_can_extend_back_across_multiple_links(self):
        tr = setup(road(0, 1, (0, 0), (100, 0), ow=True, lanes=1),
                   road(1, 2, (100, 0), (104, 0), ow=True, lanes=1),
                   road(2, 3, (104, 0), (109, 0), ow=True, lanes=1))
        driver = approach(tr, 0, 90.0, (1, 1))
        driver.nx2 = [((2, 1), 0.0)]
        tr.signals = SimpleNamespace(state_of=lambda ei, _: 2 if ei == 2 else None, stopd={(2, 1): 14.0})
        self.step(tr, 2.0)
        self.assertAlmostEqual(driver.s, 90.075, places=3)
        self.assertAlmostEqual(driver.v, 0.0)

    def test_yellow_braking_continues_to_the_buffered_stop(self):
        tr = setup(road(0, 1, (0, 0), (150, 0)))
        tr.signals = SimpleNamespace(state_of=lambda *_: 1, stopd={(0, 1): 10.0})
        driver = car(tr, 134.0, 1.8, speed=2.6)
        self.step(tr, 2.0)
        self.assertLess(driver.x, 136.0)
        self.assertAlmostEqual(driver.v, 0.0)

    def test_parked_car_behind_does_not_brake_open_lane(self):
        tr = setup(road(0, 1, (0, 0), (180, 0)))
        c = car(tr, 52.0, 1.8)
        behind = Body(47.9, 3.6, 0.0, 0, 0)
        self.step(tr, 4.0, (behind,))
        self.assertGreater(c.x, 65.0)

    def test_waiting_cross_traffic_cannot_trigger_motion_forecast(self):
        tr = setup(road(0, 1, (0, 0), (150, 0)))
        c = car(tr, 45.0, 1.8, speed=3.0)
        other = car(tr, 50.0, 3.0)
        other.h = -math.pi / 2
        entry = (other.x, other.y, 0.8, 2.0, other, other.h, 0.0)
        tr.hblk[(0, 0)] = [(3, 0, [entry])]
        self.assertIsNone(tr._cross(c))
        other.v = 1.0
        self.assertIsNotNone(tr._cross(c))

    def test_single_lane_turn_does_not_cut_across_the_opposing_lane(self):
        tr = setup(road(0, 1, (0, 0), (100, 0), width=6.5),
                   road(1, 2, (100, 0), (100, -30), width=6.5))
        driver = approach(tr, 0, 94.0, (1, 1))
        x, y, _ = tr._corner_target(driver, tr.w.edges[0], 5.0)
        self.assertAlmostEqual(x, 100.0)
        self.assertAlmostEqual(y, driver.lane)
        driver.s = driver.x = 99.5
        self.assertLess(tr._corner_target(driver, tr.w.edges[0], 5.0)[1], 0)

    def test_lost_car_does_not_jump_to_a_visible_lane(self):
        tr = setup(road(0, 1, (0, 0), (160, 0)))
        c = car(tr, 50.0, 24.0, speed=2.0)
        tr.update(0.05, 50.0, 1.0, [], [])
        self.assertGreater(c.y, 23.5)
        self.assertEqual(c.v, 0.0)

    def test_corner_guidance_looks_ahead_of_short_exit_projection(self):
        tr = setup(road(0, 1, (0, 0), (100, 0), ow=True, lanes=1),
                   road(1, 2, (100, 0), (100, 15), ow=True, lanes=1))
        driver = approach(tr, 0, 98.0, (1, 1))
        driver.x, driver.y = 98.0, 4.0
        x, y, _ = tr._corner_target(driver, tr.w.edges[0], 3.0)
        self.assertAlmostEqual(x, 100.0)
        self.assertGreaterEqual(y, driver.y + 3.0)

    def test_turn_indicator_latches_through_the_turn_and_cancels(self):
        tr = setup(road(0, 1, (0, 0), (100, 0), ow=True, lanes=1),
                   road(1, 2, (100, 0), (100, 120), ow=True, lanes=1))
        driver = approach(tr, 0, 89.0, (1, 1))
        self.step(tr, 0.05)
        self.assertEqual(driver.indicator, 1)
        for _ in range(200):
            tr.update(0.05, 80.0, 0.0, (), ())
            if driver.e == 1:
                break
        self.assertEqual(driver.e, 1)
        self.assertEqual(driver.indicator, 1)
        self.step(tr, 2.0)
        self.assertEqual(driver.indicator, 0)

    def test_hero_signals_at_low_and_boulevard_speeds(self):
        world = SimpleNamespace(hilly=False, surface=lambda *_: 3)
        for speed, direction in ((0.0, -1), (9.0, 1), (18.0, -1)):
            hero = Body(0.0, 0.0, 0.0, IDS.index("Golf Dvojka"), 0)
            hero.player_car = True
            hero.vx = speed
            for _ in range(8):
                drive(hero, 0.4, direction * 0.65, False, 0.02, world)
            self.assertEqual(hero.indicator, 0)
            self.assertEqual(turn_indicator(direction * 0.8, 10.0, max(speed, 1.0)), direction)
            for _ in range(75):
                drive(hero, 0.0, 0.0, False, 0.02, world)
            self.assertEqual(hero.indicator, 0)

    def test_all_car_indicator_mounts_stay_on_their_light_cluster_side(self):
        import gl3d
        for kind in range(len(IDS)):
            for end, mount in zip((1, -1), gl3d.indicator_mounts(kind)):
                x, y, z, width, height = mount
                with self.subTest(vehicle=IDS[kind], end=end):
                    self.assertGreater(end * x, 0)
                    self.assertGreater(min(y, z, width, height), 0.0)
                    self.assertLess(z + width * 0.5, gl3d.visual_dims(kind)[1] * 0.6)

    def test_blocked_major_road_yields_the_junction_to_an_open_exit(self):
        tr = setup(road(0, 1, (0, 0), (100, 0), ow=True, lanes=1),
                   road(2, 1, (100, 75), (100, 0), ow=True, lanes=1),
                   road(1, 3, (100, 0), (200, 0), ow=True, lanes=1),
                   road(1, 4, (100, 0), (100, -100), ow=True, lanes=1))
        tr.w.edges[0]["cls"] = "primary"
        major = approach(tr, 0, 89.0, (2, 1))
        cross = approach(tr, 1, 64.0, (3, 1))
        blocker = Body(107.0, 0.0, 0.0, 0, 0)
        self.step(tr, 0.05, (blocker,))
        self.assertEqual(set(tr.exit_claims), {cross})
        self.assertEqual(major.s, 89.0)

    def test_opposite_entries_to_single_file_road_take_turns(self):
        tr = setup(road(0, 1, (0, 0), (70, 0)),
                   road(1, 2, (70, 0), (130, 0), 3.6),
                   road(2, 3, (130, 0), (200, 0)))
        a = approach(tr, 0, 64.0, (1, 1))
        b = approach(tr, 2, 64.0, (1, -1), direction=-1)
        crossed = set()
        for _ in range(420):
            tr.update(0.05, 100.0, 0.0, (), ())
            inside = {c for c in (a, b) if c.e == 1}
            self.assertLessEqual(len(inside), 1)
            crossed.update(inside)
            if len(crossed) == 2:
                break
        self.assertEqual(crossed, {a, b})

    def test_nearest_reachable_pullout_gets_used_before_head_on(self):
        tr = setup(road(0, 1, (0, 0), (150, 0), 3.4, taper=(None, (26.0, 6.6))))
        east = car(tr, 108.0, 1.3)
        west = car(tr, 139.0, -2.0, -1)
        self.step(tr, 0.05)
        self.assertEqual(tr.passing[0][:2], (east, west))
        self.assertLess(tr.passing[0][2] - west.s, 6.0)
        self.assertFalse(self.step(tr, 9.0))
        self.assertGreater(east.x, west.x)

    def test_recent_queue_diverts_upstream_traffic_across_both_detours(self):
        tr = setup(road(0, 1, (0, 0), (100, 0)),
                   road(1, 2, (100, 0), (140, 0)),
                   road(2, 3, (140, 0), (220, 0)),
                   road(1, 4, (100, 0), (135, 35)),
                   road(1, 5, (100, 0), (135, -35)),
                   road(4, 3, (135, 35), (220, 0)),
                   road(5, 3, (135, -35), (220, 0)))
        tr.queue[(2, 1)] = 6
        tr._remember_queues(12.0)
        tr.queue.clear()
        c1 = approach(tr, 0, 45.0, (1, 1))
        c2 = approach(tr, 0, 35.0, (1, 1))
        tr.route_demand[(1, 1)] = 2
        for c in (c1, c2):
            c.nx2 = [((2, 1), 0.0)]
            tr._review_route(c, tr.w.edges[0], 100.0 - c.s)
        self.assertEqual({c1.nxt, c2.nxt}, {(3, 1), (4, 1)})
        tr._remember_queues(45.0)
        self.assertNotIn((2, 1), tr.queue_history)


class PedestrianTrafficTest(unittest.TestCase):
    def test_stopped_traffic_only_checks_pavement_near_the_vehicle_nose(self):
        tr, driver, peds, p = self.clinch()
        driver.v = 0.0
        _, _, _, length, _ = parts(driver)[0]
        reads = []
        tr.w.surface = lambda x, y: reads.append((x, y)) or 3
        tr.w.kerb = lambda *_: True
        p.x = driver.x + length + 8.0
        self.assertIsNone(peds._traffic_danger(p, [driver]))
        self.assertEqual(reads, [])
        p.x = driver.x + length + 1.0
        self.assertIsNone(peds._traffic_danger(p, [driver, driver]))
        self.assertEqual(len(reads), 1)
        tr.w.kerb = lambda *_: False
        self.assertIs(peds._traffic_danger(p, [driver])[5], driver)

    def clinch(self, walls=()):
        tr = setup(road(0, 1, (0, 0), (200, 0)))
        tr.w.kerb = lambda *_: False
        tr.w.surface = lambda *_: 3
        tr.w.on_zebra = lambda *_: True
        tr.w.edges_near = lambda *_: walls
        tr.w.walk_cells = tr.w.walk_out = {}
        driver = car(tr, 70.0, tr.lanes_of(tr.w.edges[0])[0])
        _, _, _, length, _ = parts(driver)[0]
        p = Ped()
        p.x, p.y, p.s, p.gz = driver.x + length + 0.38, driver.y, 70.0, 0.0
        peds = Peds(tr.w, random.Random(3), target=0)
        peds.list = [p]
        peds.sim = SimpleNamespace(traffic=tr)
        return tr, driver, peds, p

    def test_waiting_car_and_pedestrian_clear_on_wide_asphalt(self):
        tr, driver, peds, p = self.clinch()
        tr.update(0.05, 70, 0, (), peds.list)
        self.assertEqual(driver.v, 0.0)
        for _ in range(80):
            peds.update(0.05, 70, 0, (), lambda *_a, **_kw: None)
            tr.update(0.05, 70, 0, (), peds.list)
        self.assertIn(p, peds.list)
        self.assertGreater(driver.x, 75.0)

    def test_sealed_pedestrian_releases_a_lane_after_three_seconds(self):
        tr, driver, peds, p = self.clinch()
        x, y = p.x, p.y
        walls = ((x-.45, y-.45, x+.45, y-.45), (x+.45, y-.45, x+.45, y+.45),
                 (x+.45, y+.45, x-.45, y+.45), (x-.45, y+.45, x-.45, y-.45))
        tr.w.edges_near = lambda *_: walls
        for _ in range(90):
            peds.update(0.05, 70, 0, (), lambda *_a, **_kw: None)
            tr.update(0.05, 70, 0, (), peds.list)
        self.assertNotIn(p, peds.list)
        self.assertGreater(driver.x, 71.0)

    def test_stopped_bus_releases_when_walker_clears_its_nose(self):
        from transit import Transit
        tr, _, peds, p = self.clinch()
        b = Body(65.0, 2.0, 0.0, BUS, 0)
        b.ctl, b.az = (0, 0, True), 0.0
        _, _, _, length, _ = parts(b)[0]
        p.x, p.y = b.x + length + 0.5, b.y
        bus = SimpleNamespace(body=b)
        transit = Transit.__new__(Transit)
        transit.sim = SimpleNamespace(w=tr.w, peds=peds)
        self.assertTrue(transit._pedestrian_in_path(bus))
        p.gz = 4.0
        self.assertFalse(transit._pedestrian_in_path(bus))
        p.gz = 0.0
        for _ in range(25):
            peds._avoid_traffic(p, (b,), 0.05)
        self.assertFalse(transit._pedestrian_in_path(bus))

    def test_pedestrian_jumps_away_from_approaching_car_off_zebra(self):
        tr = setup(road(0, 1, (0, 0), (150, 0)))
        tr.w.kerb = lambda x, y: abs(y) > 3.6
        tr.w.surface = lambda x, y: 0 if abs(y) > 3.6 else 3
        tr.w.on_zebra = lambda *_: False
        tr.w.walk_cells = {}
        peds = Peds(tr.w, random.Random(3), target=0)
        p = Ped()
        p.x, p.y = 70.0, 1.85
        approaching = car(tr, 64.0, 1.8, speed=8.0)
        self.assertTrue(peds._avoid_traffic(p, (approaching,), 0.05))
        self.assertGreater(p.hy, 0.0)
        self.assertGreater(p.vault_path[3], p.y)

    def test_pedestrian_seeks_same_side_refuge_only_when_traffic_threatens(self):
        tr = setup(road(0, 1, (0, 0), (150, 0)))
        tr.w.kerb = lambda x, y: 3.6 < abs(y) < 6.0
        tr.w.surface = lambda x, y: 3 if abs(y) <= 3.6 else 0
        tr.w.walk_cells = {}
        peds = Peds(tr.w, random.Random(3), target=0)
        p = Ped()
        p.x, p.y, p.gz = 70.0, 1.9, 0.0
        approaching = car(tr, 61.0, 1.8, speed=8.0)
        for _ in range(30):
            peds._avoid_traffic(p, (approaching,), 0.05)
        self.assertGreater(p.y, 3.6)
        self.assertEqual(p.mode, "walk")
        p2 = Ped()
        p2.x, p2.y = 70.0, 4.4
        self.assertFalse(peds._avoid_traffic(p2, (approaching,), 0.05))
        self.assertEqual(p2.y, 4.4)

    def test_pedestrian_clears_lane_when_a_vehicle_has_already_yielded(self):
        tr = setup(road(0, 1, (0, 0), (150, 0)))
        tr.w.kerb = lambda x, y: 3.6 < y < 6.0
        tr.w.surface = lambda x, y: 3 if abs(y) <= 3.6 else 0
        tr.w.walk_cells = {}
        peds = Peds(tr.w, random.Random(3), target=0)
        p = Ped()
        p.x, p.y, p.gz = 70.0, 1.9, 0.0
        waiting = car(tr, 66.0, 1.8)
        for _ in range(28):
            peds._avoid_traffic(p, (waiting,), 0.05)
        self.assertGreater(p.y, 3.6)

    def test_pedestrian_vaults_low_car_when_approaching_traffic_cuts_off_refuge(self):
        tr = setup(road(0, 1, (0, 0), (150, 0)))
        tr.w.kerb = lambda x, y: y < -1.7
        tr.w.surface = lambda x, y: 3
        tr.w.edges_near = lambda *_: []
        tr.w.walk_cells = {}
        peds = Peds(tr.w, random.Random(3), target=0)
        p = Ped()
        p.x, p.y, p.gz = 70.0, 1.45, 0.0
        barrier = car(tr, 70.0, 0.0)
        approaching = car(tr, 63.5, 1.45, speed=8.0)
        self.assertTrue(peds._avoid_traffic(p, (barrier, approaching), 0.05, barrier))
        self.assertIsNotNone(p.vault_path)
        for _ in range(19):
            if p.vault_path is not None:
                peds._advance_vault(p, 0.05)
        self.assertLess(p.y, -1.7)
        self.assertEqual(p.hy, 0.0)


class PlayerHandlingTest(unittest.TestCase):
    def test_destroyed_aircraft_can_eject_its_occupant(self):
        world = SimpleNamespace(ground_y=lambda *_: 0.0, edges_near=lambda *_: ())
        sim = Sim.__new__(Sim)
        sim.mode, sim.w, sim.riding = "car", world, None
        sim.weapon, sim.guns = "fist", {}
        sim.car = Body(0.0, 0.0, 0.0, vehicles.HELI, 0)
        sim.car.az = 20.0
        sim.ev = lambda *_args, **_kwargs: None
        sim.exit_car()
        self.assertEqual(sim.mode, "car")
        sim.exit_car(force=True)
        self.assertEqual(sim.mode, "foot")
        self.assertEqual(sim.walker.az, 20.0)

    def test_manual_steering_response_and_bus_radius(self):
        world = SimpleNamespace(hilly=False, ground_y=lambda *_: 0.0, surface=lambda *_: 3)
        b = Body(0, 0, 0, 0, 0)
        b.player_car = True
        drive(b, 0.0, 1.0, False, 0.01, world)
        self.assertAlmostEqual(b.steer, 9.0 * 0.01 * HERO["drv"] * 0.8 * (1.0 - STEER_TWITCH_CUT) * STEER_SENS[0] / 3.0 * 1.25)
        self.assertAlmostEqual(turn_radius_factor(5, BUS), 0.9 * turn_radius_factor(5))
        self.assertAlmostEqual(turn_radius_factor(5, ARTIC_BUS), 0.9 * 0.75 * 0.9)

    def test_player_walking_rotation_is_300_degrees_per_second(self):
        world = SimpleNamespace(hilly=False, pg2=None, ground_y=lambda *_: 0.0, level=lambda *_, **_kw: 0.0,
                                edges_near=lambda *_: (), points_near=lambda *_: ())
        walker = Walker(0.0, 0.0, 0.0)
        walker.update(0.1, 1.0, 1.0, False, world)
        self.assertAlmostEqual(math.degrees(walker.h), 30.0)


class ArticulatedBusTest(unittest.TestCase):
    def test_ambient_bus_rear_swing_checks_adjacent_vehicle(self):
        tr = setup(road(0, 1, (0, 0), (150, 0)))
        bus = car(tr, 60.0, 0.0)
        bus.kind, bus.trh = ARTIC_BUS, -0.7
        tow(bus)
        obstacle = (58.5, 4.2, 0.0, 2.0, 0.85)
        self.assertTrue(all(_sat(_corners(*p), p[2], _corners(*obstacle), 0.0) is None for p in parts(bus)))
        tr.ph = {(3, 0): [(58.5, 4.2, 0.85, 2.0, 0.0, 0.0)]}
        self.assertFalse(tr._step_clear(bus, 61.0, 0.0, 0.12))
        tr.ph.clear()
        self.assertTrue(tr._step_clear(bus, 61.0, 0.0, 0.12))

    def test_return_trip_uses_city_block_to_rejoin_outbound_road(self):
        tr = setup(road(0, 1, (-60, 0), (0, 0)),
                   road(1, 2, (0, 0), (50, 0), ow=True),
                   road(2, 3, (50, 0), (50, 50), ow=True),
                   road(3, 4, (50, 50), (0, 50), ow=True),
                   road(4, 1, (0, 50), (0, 0), ow=True))
        loop = fastest_route(tr.w, 1, 1, (0, 0), incoming=(0, 1), outgoing=(0, -1))
        self.assertEqual(loop, ((1, 1), (2, 1), (3, 1), (4, 1)))
        self.assertEqual(fastest_route(tr.w, 1, 1, (0, 0), incoming=(0, 1), outgoing=(1, 1)), ())

    def test_bus_progress_stays_on_outbound_segment_beside_return_lane(self):
        from transit import Bus, Line, Transit
        points = [(0, 0), (80, 0), (80, 10), (70, 10), (70, 2), (1, 2), (-20, 2)]
        body = Body(40, 1.8, 0.0, ARTIC_BUS, 0)
        bus = Bus(Line({"ref": "QA"}, points), body, 0)
        transit = Transit.__new__(Transit)
        transit.sim = SimpleNamespace(w=SimpleNamespace())
        transit._lane = lambda *_: (1.8, 3.7, 0.0, 10.0)
        transit._squeeze = lambda _: 0.0
        transit._posts = lambda *_: (0.0, False)
        transit._gap = lambda _: None
        transit._pedestrian_in_path = lambda _: False
        for x in range(40, 68):
            body.x = x
            transit._drive(bus, 0.1)
            self.assertAlmostEqual(bus.s, x)
            self.assertEqual(bus.i, 0)

    def test_transit_uses_swept_footprint_for_nearby_vehicles(self):
        from transit import Transit
        tr = setup(road(0, 1, (0, 0), (150, 0)))
        intruder = car(tr, 54.0, 0.0)
        bus = Body(40, 0, 0, ARTIC_BUS, 0)
        transit = Transit.__new__(Transit)
        transit.sim = SimpleNamespace(traffic=tr, bodies=[bus])
        self.assertLess(transit._swept_traffic_gap(bus, 8.0), 6.0)
        intruder.y = 4.0
        self.assertIsNone(transit._swept_traffic_gap(bus, 8.0))

    def test_bus_does_not_integrate_through_a_car_that_cuts_in(self):
        from transit import Transit
        tr = setup(road(0, 1, (0, 0), (150, 0)))
        tr.w.surface = lambda *_: 3
        car(tr, 40.0 + DIMS[ARTIC_BUS][0] / 2 + DIMS[0][0] / 2 + 0.04, 0.0)
        bus = Body(40.0, 0.0, 0.0, ARTIC_BUS, 0)
        bus.vx = 4.0
        transit = Transit.__new__(Transit)
        transit.sim = SimpleNamespace(traffic=tr, bodies=[bus], w=tr.w)
        transit.drive_body(bus, (0.5, 0.0, False), 0.05)
        self.assertEqual((bus.x, bus.vx), (40.0, 0.0))
        self.assertTrue(bus.braking)

    def test_bus_can_back_away_from_contact_with_a_clear_rear(self):
        from transit import Transit
        tr = setup(road(0, 1, (0, 0), (150, 0)))
        tr.w.surface = lambda *_: 3
        tr.w.kerb = lambda *_: False
        bus = Body(40.0, 0.0, 0.0, ARTIC_BUS, 0)
        other = car(tr, bus.x + (DIMS[ARTIC_BUS][0] + DIMS[0][0]) * 0.5 + 0.04, 0.0)
        transit = Transit.__new__(Transit)
        transit.sim = SimpleNamespace(traffic=tr, bodies=[bus], w=tr.w, mode="car", peds=SimpleNamespace(list=[]))
        rear = bus.x - DIMS[ARTIC_BUS][0] * 0.5
        transit.sim.peds.list.append(SimpleNamespace(x=rear - 0.5, y=0.0, gz=0.0))
        for _ in range(100):
            transit.drive_body(bus, (1.0, 0.0, False), 0.05)
            self.assertGreaterEqual(bus.x, 40.0)
        transit.sim.peds.list.clear()
        minimum_x = bus.x
        for _ in range(120):
            transit.drive_body(bus, (1.0, 0.0, False), 0.05)
            minimum_x = min(minimum_x, bus.x)
            self.assertLess(bus.x, other.x - (DIMS[ARTIC_BUS][0] + DIMS[0][0]) * 0.5 + 0.01)
        self.assertLess(minimum_x, 39.5)

    def test_length_and_section_ratio(self):
        bus = Body(0, 0, 0, ARTIC_BUS, 0)
        front, rear = parts(bus)
        self.assertAlmostEqual((front[3] + rear[3]) * 2, DIMS[IDS.index("JSP Dvokatnik")][0] * 1.5)
        self.assertAlmostEqual(rear[3] / front[3], 0.7)

    def test_front_turns_and_rear_axle_tracks_joint(self):
        world = SimpleNamespace(hilly=False, surface=lambda *_: 1)
        bus = Body(0, 0, 0, ARTIC_BUS, 0)
        bus.vx = 3.0
        tow(bus)
        max_bend = 0.0
        for _ in range(48):
            drive(bus, 0.0, 1.0, False, 0.04, world)
            bend = abs(math.remainder(bus.h - bus.trh, math.tau))
            max_bend = max(max_bend, bend)
            joint = (bus.x + ARTIC_HINGE * math.cos(bus.h), bus.y + ARTIC_HINGE * math.sin(bus.h))
            self.assertAlmostEqual(math.dist(joint, bus.tra), ARTIC_HINGE - ARTIC_REAR_AXLE)
            self.assertLessEqual(bend, ARTIC_JACK + 1e-12)
            self.assertEqual(parts(bus)[1][2], bus.trh)
        self.assertGreater(bus.h, 0.75)
        self.assertGreater(max_bend, 0.3)
        for _ in range(120):
            drive(bus, 0.25, 0.0, False, 0.04, world)
        self.assertLess(abs(math.remainder(bus.h - bus.trh, math.tau)), 0.05)

    def test_route_bus_follows_a_sharp_corner_in_both_directions(self):
        from transit import Bus, Line, Transit
        world = SimpleNamespace(hilly=False, surface=lambda *_: 1)
        transit = Transit.__new__(Transit)
        transit.sim = SimpleNamespace(w=world)
        transit._lane = lambda *_: (1.8, 3.7, 0.0, 10.0)
        transit._squeeze = lambda _: 0.0
        transit._posts = lambda *_: (0.0, False)
        transit._gap = lambda _: None
        transit._pedestrian_in_path = lambda _: False
        for sign in (-1, 1):
            with self.subTest(direction=sign):
                points = [(0, 0), (15, 0), (25, 0), (35, 0), (35, 10 * sign),
                          (35, 25 * sign), (35, 40 * sign), (35, 55 * sign), (35, 80 * sign)]
                body = Body(10, 1.8, 0, ARTIC_BUS, 0)
                body.vx = 4.0
                bus = Bus(Line({"ref": "QA"}, points), body, 1)
                bend = 0.0
                for _ in range(360):
                    transit._drive(bus, 1 / 30)
                    drive(body, *body.ctl, 1 / 30, world)
                    bend = max(bend, abs(math.remainder(body.h - body.trh, math.tau)))
                self.assertGreater(sign * body.y, 25.0)
                self.assertAlmostEqual(body.x, 35 - 1.8 * sign, delta=0.5)
                self.assertAlmostEqual(body.h, sign * math.pi / 2, delta=0.1)
                self.assertGreater(bend, 0.4)

    def test_route_bus_moves_left_before_entering_a_left_turn(self):
        from transit import Bus, Line, Transit
        world = SimpleNamespace(hilly=False, surface=lambda *_: 1)
        transit = Transit.__new__(Transit)
        transit.sim = SimpleNamespace(w=world)
        transit._lane = lambda *_: (5.4, 7.2, 0.0, 10.0, 1.8)
        transit._near = lambda *_, **_kw: []
        transit._squeeze = lambda _: 0.0
        transit._posts = lambda *_: (0.0, False)
        transit._gap = lambda _: None
        transit._pedestrian_in_path = lambda _: False
        for kind in (BUS, ARTIC_BUS):
            with self.subTest(kind=kind):
                line = Line({"ref": "QA"}, [(0, 0), (40, 0), (80, 0), (120, 0), (120, -40), (120, -90)])
                body = Body(65, 5.4, 0, kind, 0)
                body.vx = 7.0
                bus = Bus(line, body, 1)
                transit._near = lambda *_, **_kw: [(-5.0, 1.8, 0.9, 8.0)]
                transit._drive(bus, 1 / 30)
                self.assertEqual(bus.lane_off, 5.4)
                transit._near = lambda *_, **_kw: []
                for _ in range(600):
                    transit._drive(bus, 1 / 30)
                    drive(body, *body.ctl, 1 / 30, world)
                    if body.x > 105:
                        break
                self.assertGreater(body.x, 105)
                self.assertLess(abs(body.y - 1.8), 0.5)
                for _ in range(450):
                    transit._drive(bus, 1 / 30)
                    drive(body, *body.ctl, 1 / 30, world)
                self.assertLess(body.y, -20.0)

    def test_bellows_joins_both_sections_at_full_lock(self):
        import gl3d
        arrays = gl3d.car_arrays(ARTIC_BUS, 0, steer_wheels=True)
        front = gl3d._bus_section(arrays)[0]
        rear = gl3d._bus_section(arrays, rear=True)[0]
        self.assertGreater(len(front), 0)
        self.assertGreater(len(rear), 0)
        self.assertGreater(float(front[:, 0].max() - front[:, 0].min()), float(rear[:, 0].max() - rear[:, 0].min()))
        gap = gl3d._BUS_BELLOWS_HALF
        self.assertAlmostEqual(float(front[:, 0].min()), ARTIC_HINGE + gap, places=5)
        self.assertAlmostEqual(float(rear[:, 0].max()), ARTIC_HINGE - gap, places=5)
        gap += gl3d._BUS_BELLOWS_OVERLAP
        width = gl3d.visual_dims(ARTIC_BUS)[1]
        for bend in (-ARTIC_JACK, 0.0, ARTIC_JACK):
            pos, uv, color = gl3d.bus_bellows_arrays(bend)
            rear_corner = (ARTIC_HINGE - gap * math.cos(bend) - width * 0.5 * math.sin(bend),
                           0.34, -gap * math.sin(bend) + width * 0.5 * math.cos(bend))
            self.assertLess(min(math.dist(v, rear_corner) for v in pos), 1e-6)
            self.assertEqual(len(pos), len(uv))
            self.assertEqual(len(pos), len(color))

    def test_slip_lane_diverge_fork_does_not_create_phantom_reservation_stop(self):
        # One-way boulevard splitting into a straight continuation + right-hand slip link
        slip = road(1, 3, (80, 0), (110, 30), 4.8, ow=True, directional_lanes=(1, 0))
        slip["cls"] = "tertiary_link"
        edges = [
            road(0, 1, (0, 0), (80, 0), 9.8, ow=True, directional_lanes=(3, 0)),
            road(1, 2, (80, 0), (140, 0), 9.8, ow=True, directional_lanes=(3, 0)),
            slip,
        ]
        tr = setup(*edges)
        self.assertIn(1, tr.diverge_forks)
        # Put a stopped car just past the fork on edge 1 (simulating a downstream red-light queue)
        blocker = car(tr, 85.0, 0.0)
        blocker.e, blocker.s, blocker.v = 1, 5.0, 0.0
        approaching = approach(tr, 0, 62.0, (1, 1))
        approaching.v = 8.0
        tr.update(0.05, 80.0, 0.0, (), ())
        # Car should NOT be stopped 11 m upstream by a phantom junction reservation at the diverge fork
        self.assertNotIn(approaching, tr._mine)
        self.assertNotIn(approaching, tr._blocked_exits)

    def test_candidate_signals_pair_opposing_axes_into_shared_phases(self):
        import signals
        edges = [
            road(0, 4, (-40, 0), (0, 0), 13.0, ow=True),
            road(1, 4, (40, 0), (0, 0), 13.0, ow=True),
            road(2, 4, (0, -40), (0, 0), 13.0, ow=True),
            road(3, 4, (0, 40), (0, 0), 13.0, ow=True),
        ]
        node = ("candidate", "city", 680)
        sigs = [
            (node, 0, 1, 1139, -10.0, 0.0, 0.0, 0.0, 5.0, 10.0),
            (node, 1, 1, 2883, 10.0, 0.0, 0.0, 0.0, 5.0, 10.0),
            (node, 2, 1, 1197, 0.0, -10.0, 0.0, 0.0, 5.0, 10.0),
            (node, 3, 1, 2837, 0.0, 10.0, 0.0, 0.0, 5.0, 10.0),
        ]
        tr = setup(*edges, signals=sigs)
        sg = signals.Signals(tr.w)
        phases, _walk, _clear, total = sg.candidate_phases[node]
        # 4 opposing approaches must collapse into 2 axis phases, not 4 sequential phases
        self.assertEqual(len(phases), 2)
        self.assertEqual(phases[0][0], frozenset({1139, 2883}))
        self.assertEqual(phases[1][0], frozenset({1197, 2837}))
        self.assertLess(total, 65.0)
        # Opposing eastbound and westbound approaches show green simultaneously
        sg.t = 1.0
        self.assertEqual(sg.state_of(0, 1), 0)
        self.assertEqual(sg.state_of(1, 1), 0)
        self.assertEqual(sg.state_of(2, 1), 2)
        self.assertEqual(sg.state_of(3, 1), 2)

    def test_lane_stop_reroutes_stalled_car_to_legal_exit_for_physical_lane(self):
        edges = [
            road(0, 1, (0, 0), (80, 0), 9.8, ow=True, directional_lanes=(3, 0)),
            road(1, 2, (80, 0), (140, 0), 9.8, ow=True, directional_lanes=(3, 0)),
            road(1, 3, (80, 0), (80, -60), 6.5, ow=True, directional_lanes=(2, 0)),
            road(2, 4, (140, 0), (140, 60), 9.8, ow=True, directional_lanes=(3, 0)),
            road(4, 0, (140, 60), (0, 0), 9.8, ow=True, directional_lanes=(3, 0)),
            road(3, 0, (80, -60), (0, 0), 6.5, ow=True, directional_lanes=(2, 0)),
        ]
        edges[0]["turn"] = ("left|through|through", "")
        tr = setup(*edges)
        c = approach(tr, 0, 70.0, (2, 1))
        # Car physically sits in rightmost lane (lidx=2) while lidx drifted toward 0 for a left turn
        lanes = tr.lanes_of(edges[0], 1)
        c.lane = lanes[2]
        c.lidx = 0
        c.stuck = 2.0
        tr._review_turn(c, edges[0], 1, 10.0)
        # Must reroute onto straight exit (edge 1) matching physical lane 2
        self.assertEqual(c.nxt, (1, 1))
        self.assertEqual(c.lidx, 2)

    def test_wfg_three_car_circular_deadlock_breaks_without_hanging(self):
        edges = [
            road(0, 1, (0, 0), (60, 0), 6.5, ow=True),
            road(1, 2, (60, 0), (60, 60), 6.5, ow=True),
            road(2, 0, (60, 60), (0, 0), 6.5, ow=True),
        ]
        tr = setup(*edges)
        a = approach(tr, 0, 30.0, (1, 1))
        b = approach(tr, 1, 30.0, (2, 1))
        c = approach(tr, 2, 30.0, (0, 1))
        for x_ in (a, b, c):
            x_.v = 0.0
            x_.stuck = 6.0
        a.blk, b.blk, c.blk = b, c, a
        tr.ph = {}
        tr._coordinate_jams({})
        # At least one member of the 3-car cycle must begin retreating or ghost-clearing
        self.assertTrue(any(x_.rev > 0 or x_.ghost > 0 for x_ in (a, b, c)))

    def test_ai_car_brakes_smoothly_without_instant_stop(self):
        edges = [road(0, 1, (0, 0), (150, 0), 7.2, ow=True)]
        tr = setup(*edges)
        c = car(tr, 40.0, 0.0, speed=10.0)
        # Suddenly force a red signal stop line right at the bumper
        tr._red_rem = lambda *_args, **_kwargs: 0.0
        dt = 0.05
        speeds = [c.v]
        for _ in range(30):
            tr.update(dt, 40.0, 0.0, (), ())
            speeds.append(c.v)
        # First tick must NOT snap from 10 m/s to 0 instantaneously
        self.assertGreater(speeds[1], 8.0)
        self.assertLess(speeds[1], 10.0)
        # Every tick's deceleration must stay within EMERG_DECEL (+ small epsilon)
        for v0, v1 in zip(speeds, speeds[1:]):
            self.assertLessEqual(v0 - v1, tr.EMERG_DECEL * dt + 1e-6)
        # And the car still comes to a complete stop within ~1.5 s
        self.assertLess(speeds[-1], 0.1)


if __name__ == "__main__":
    unittest.main()
