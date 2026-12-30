"""Exercise the two walk-in malls without a cached city or an Ultra download."""
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import mallwalk
import poi


def plan(x, count):
    def ring(w):
        return [[x-w, -w], [x+w, -w], [x+w, w], [x-w, w]]
    floors = [4*k for k in range(count)]
    return dict(floors=floors, ceilings=[y+3.5 for y in floors],
                rooms=[[ring(25)]] + [[ring(25), ring(3)] for _ in floors[1:]],
                voids=[[ring(3)] for _ in floors[1:]],
                lanes=[[[a, b, y] for a, b in ring(16)] for y in floors],
                shops=[dict(name="books", kind="books", seller=0, x=x+6, z=0, y=y, h=0.,
                            at=[x+5, 0], seats=[[x+6, 2, 0.]]) for y in floors])


class MallWalk(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        world = self.world = SimpleNamespace(ultra_roofs={}, ultra_shapes=[], gates={}, _ultra=SimpleNamespace(sources={}))
        for i, (shell, interior) in enumerate(list(mallwalk.SITES.items())[:2]):
            for name in (shell, interior):
                asset = Path(tmp.name) / name / (name + ".glb")
                asset.parent.mkdir()
                world._ultra.sources[name] = asset
            asset.with_name("manifest.json").write_text(json.dumps([{"hall": plan(i*200, 2+i)}]), encoding="utf-8")
            world.ultra_roofs[i] = shell, (), 0., 20., 0., 0.
            world.ultra_shapes.append((interior, {"all": True}, (0.,0.,0.)))
            world.gates[i] = [True]
        self.pois = poi.Pois([(5, 0, "shop", "old"), (90, 30, "shop", "outside")])
        self.sales = []
        self.pois.served = self.sales.append
        self.gtc = SimpleNamespace(enabled=True, box=(-256,-100,-64,64), update=lambda sim,dt: None,
                                   in_hall=lambda x,z: -256<x< -100 and -64<z<64)
        self.wk = SimpleNamespace(x=5., y=0., az=0., health=100, roof=None)
        self.sim = SimpleNamespace(mode="foot", client=False, walker=self.wk, clock=SimpleNamespace(hour=14.),
                                   peds=SimpleNamespace(list=[]), focus=lambda: (self.wk.x, self.wk.y), ev=lambda *a, **k: None)

    def test_single_store_strip_lights_leave_hall_bounds_at_original_origin(self):
        shop = plan(0, 1)
        shop.update(lighting=[10, 5, 1, 0, [[-10, -5, 10, 5]]])
        original = mallwalk.Hall(shop)
        self.assertEqual(original.grid, [10, 5, 0, 0])
        shop["stripOrigin"] = [3., 4.]
        tiled = mallwalk.Hall(shop)
        self.assertEqual(tiled.light, original.light)
        self.assertEqual(tiled.grid, [3., 4., -3.5, 0])

    def test_only_installed_goce_replaces_false_school_yard(self):
        import compounds
        yard = compounds.Compound("public", "residence",
                                  [(-3128,-216), (-3096,-216), (-3096,-152), (-3128,-152)], "school")
        self.assertFalse(compounds._goce_yard(self.world, yard))
        self.world._ultra.sources["tower"] = Path("osm_176705487_Goce.glb")
        self.assertFalse(compounds._goce_yard(self.world, yard))
        self.world.ultra_roofs[33] = "tower", (), 0., 20., 0., 0.
        self.assertTrue(compounds._goce_yard(self.world, yard))
        yard.service = "health"
        self.assertFalse(compounds._goce_yard(self.world, yard))

    def test_requires_matching_open_shell_and_collision(self):
        self.world.gates.pop(0)
        self.world.ultra_shapes.pop(1)
        self.assertIs(mallwalk.load(self.world, self.gtc, self.pois), self.gtc)
        self.assertEqual(self.pois.near(5, 0, 0)[3], "old")
        self.assertIs(mallwalk.load(SimpleNamespace(), self.gtc, self.pois), self.gtc)

    def test_equipment_counter_grants_a_pickup_once(self):
        import fieldgear
        key = "osm_square_biser_inside"
        path = self.world._ultra.sources[key].with_name("manifest.json")
        data = json.loads(path.read_bytes())
        data[0]["hall"]["shops"] = [dict(name="ЕЛЕКТРОЕЛЕМЕНТ", kind="equipment",
            seller=59, x=-9, z=0, y=4, h=0., at=[-10, 0], seats=[])]
        path.write_text(json.dumps(data), encoding="utf-8")
        mallwalk.load(self.world, self.gtc, self.pois)
        place = self.pois.near(-10, 0, 4)
        self.assertEqual(place[3], "ЕЛЕКТРОТАЛЕНТ")
        self.wk.x, self.wk.az, self.wk.inv_t, self.wk.anim = -10, 4, 0., 0.
        self.sim.near_kiosk = lambda *args: None
        self.sim.money, self.sim.stats, self.sim.kit = 0, {}, None

        def order(pick):
            return self.pois.update(5., self.sim, 0., pick, lambda *a: None,
                                    SimpleNamespace(add=lambda *a: None))

        self.assertFalse(order(0))
        self.sim.kit = fieldgear.Kit([(15, 2, "torch")])
        self.assertFalse(order(0))
        self.sim.money = 3000
        for i, item in enumerate(self.pois.menu_of(place)[1]):
            before = self.sim.money
            self.assertTrue(order(i))
            for _ in range(3):
                order(None)
            self.assertIn(item[5], self.sim.kit.owned)
            self.assertFalse(order(i))
            self.assertEqual(self.sim.money, before-item[1])
        self.assertEqual(self.sim.kit.sites, [])
        self.assertEqual(self.sim.stats["poi"], 3)

    def test_dining_requires_installed_counter_and_charges_once(self):
        key = "osm_square_biser_dining"
        asset = next(iter(self.world._ultra.sources.values())).parents[1] / key / (key + ".glb")
        asset.parent.mkdir()
        shop = dict(name="ПИЦА", kind="pizza", seller=47, x=-9, z=0, y=4, h=0.,
                    at=[-10, 0], seats=[[-13, 1, 0.]])
        asset.with_name("manifest.json").write_text(json.dumps([{"dining": [shop]}]), encoding="utf-8")
        self.world._ultra.sources[key] = asset
        mallwalk.load(self.world, self.gtc, self.pois)
        self.assertIsNone(self.pois.near(-10, 0, 4))
        self.world.ultra_shapes.append((key, {"all": True}, (0.,0.,0.)))
        malls = mallwalk.load(self.world, self.gtc, self.pois)
        place = self.pois.near(-10, 0, 4)
        self.assertEqual(place[3], "ПИЦА")
        self.assertIsNone(self.pois.near(-10, 0, 0))
        self.assertIn((-10, 0, 4), malls.counters)
        menu = self.pois.menu_of(place)[1]
        pick = next(i for i, item in enumerate(menu) if item[1] > 0)
        _, price, heal, gain, *_ = menu[pick]
        self.wk.x, self.wk.az, self.wk.health = -10, 4, 45
        self.wk.inv_t = self.wk.anim = 0.
        self.sim.near_kiosk = lambda *args: None
        self.sim.money, self.sim.stats = 0, {}
        popups = SimpleNamespace(add=lambda *args: None)

        def order(choice):
            return self.pois.update(5., self.sim, 0., choice, lambda *args: None, popups)

        self.assertFalse(order(pick))
        self.assertEqual((self.sim.money, self.wk.health), (0, 45))
        self.sim.money = price + 10
        self.assertTrue(order(pick))
        for _ in range(4):
            order(None)
        self.assertEqual(self.sim.money, 10 + gain)
        self.assertEqual(self.wk.health, min(100, 45 + heal))
        self.assertEqual(self.sim.stats["poi"], 1)
        self.assertFalse(self.wk.hidden)
        self.assertIsNone(self.pois.state)

    def test_index_matches_halls_on_cell_edges_and_holes(self):
        malls = mallwalk.load(self.world, self.gtc, self.pois)
        malls.halls[0].rooms[0].append([[-2,-2],[2,-2],[2,2],[-2,2]])
        self.assertFalse(malls.in_hall(0,0))
        for x in (-257,-256,-255,-192,-100,-64,-25,-2,0,2,3,25,175,192,224,225,250):
            for z in (-65,-64,-63,-25,-1,0,1,25,63,64,65):
                expected = self.gtc.in_hall(x,z) or any(h.in_hall(x,z) for h in malls.halls)
                self.assertEqual(malls.in_hall(x,z), expected, (x,z))

    def test_visitors_counters_and_exit(self):
        malls = mallwalk.load(self.world, self.gtc, self.pois)
        self.assertTrue(all(malls.in_hall(x, 0) for x in (-200, 0, 200)))
        self.assertFalse(malls.in_hall(90, 30))
        self.assertEqual(self.pois.near(90, 30)[3], "outside")
        self.assertIsNone(self.pois.near(5, 0, 2))
        for i, hall in enumerate(malls.halls):
            self.wk.x, self.wk.az = 5+i*200, hall.floors[-1]
            malls.update(self.sim, .6)
            self.assertIs(self.wk.roof, hall)
            guests = self.sim.peds.list
            self.assertTrue(guests and all(p.guest and p.mode == "play" for p in guests))
            walkers = [p for p in guests if hasattr(p, "along")]
            self.assertTrue(walkers)
            before = walkers[0].along
            malls.update(self.sim, .1)
            self.assertGreater(walkers[0].along, before)
            place = self.pois.near(self.wk.x, 0, self.wk.az)
            self.assertEqual(place[4], self.wk.az)
            self.assertTrue(self.pois.menu_of(place)[1])
            self.pois.served(place)
            self.assertGreater(hall.people["sell", len(hall.floors)-1].give, hall.t)
        self.wk.x = 800
        malls.update(self.sim, .6)
        self.assertEqual(self.sim.peds.list, [])
        self.assertIsNone(self.wk.roof)
        original = (-200, 5, "shop", "books", 0., 0.)
        self.pois.served(original)
        self.assertEqual(self.sales, [original])

    def test_short_lanes_fill_from_inside_and_respect_railings(self):
        tiny = plan(0, 3)
        tiny["lanes"] = [[[x, z, y] for x, z in ((1.5, 6), (8.5, 6), (8.5, 12), (1.5, 12))]
                         for y in tiny["floors"]]
        self.wk.y, self.wk.az = 9., 4.
        hall = mallwalk.Hall(tiny)
        for _ in range(600):
            hall.update(self.sim, 1/30)
            walkers = [p for key, p in hall.people.items() if key[0] == "walk"]
            self.assertTrue(0 < len(walkers) <= 7)
            for person in walkers:
                self.assertLessEqual(abs(person.aside), .35)
                self.assertTrue(.85 < person.x < 9.15 and 5.35 < person.y < 12.65)
        self.assertEqual((mallwalk.gtchall.Hall.spawn_distance, mallwalk.gtchall.Hall.guest_limit,
                          mallwalk.gtchall.Hall.spread), (12., 26, .75))

    def test_tread_across_grid_boundary_and_lighting(self):
        import gl3d
        self.world.pg2 = {}
        interior = list(mallwalk.SITES.values())[1]
        path = self.world._ultra.sources[interior].with_name("manifest.json")
        data = json.loads(path.read_text(encoding="utf-8"))
        hall = data[0]["hall"]
        hall["treads"] = [[200., 0., 1., 0., .19, 1.11, .19]]
        hall["lighting"] = [200., 0., 1., 0., [[-1., -2., 1., 2.]]]
        path.write_text(json.dumps(data), encoding="utf-8")
        malls = mallwalk.load(self.world, self.gtc, self.pois)
        self.assertEqual(set(self.world.pg2), {(24, -1), (24, 0), (25, -1), (25, 0)})
        for parts in self.world.pg2.values():
            self.assertEqual(parts[0][-2:], (.19, .19))
        self.wk.x = 200.
        malls.update(self.sim, .1)
        self.assertEqual(gl3d._sun_state["mallGrid"], [200., 0., 4., 0.])
        self.assertEqual(gl3d._sun_state["hall"][0][:4], [200., 0., 1., 2.])
        self.wk.x = -200.
        malls.update(self.sim, .1)
        self.assertEqual(gl3d._sun_state["hall"], malls.gtc_light)
        self.assertEqual(gl3d._sun_state["mallGrid"][2], 0.)

    def test_keep_remote_stair_mesh_detailed_inside(self):
        from renderer_v2.streaming import BuildingStream
        virtual = self.world._ultra
        virtual.sources["flight"] = Path("osm_square_tri_steps.glb")
        mallwalk.load(self.world, self.gtc, self.pois)
        off = 1 << 44
        virtual.entries = {off: (None, None, [("bin", "flight", 0, 3, 0)])}
        self.world.chunks = {0: {"lod": [((300, 0, 0), (304, 3, 2), [(17, 0, 3)])]}}
        stream = BuildingStream()
        self.addCleanup(stream.worker.shutdown)
        stream.eye = (200, 1, 0)
        self.assertEqual(stream.levels(SimpleNamespace(world=self.world), 0, off), (0,))
        stream.eye = (-400, 1, 0)
        self.assertEqual(stream.levels(SimpleNamespace(world=self.world), 0, off), (3,))

    def test_clients_and_camera(self):
        malls = mallwalk.load(self.world, self.gtc, self.pois)
        self.sim.client = True
        malls.update(self.sim, .1)
        self.assertFalse(self.sim.peds.list)
        for i, hall in enumerate(malls.halls):
            x = i*200
            self.assertEqual(hall.view(x, 0, 0, x, 0, 5), (x, 0, 5))
            self.assertLess(hall.view(x+10, 0, 0, x+10, 0, 5)[2], 3.5)
            self.assertLess(hall.view(x+10, 0, 0, x+31, 0, 2)[0], x+25)
            self.assertIsNone(hall.level(x+10, 0, hall.ceilings[-1]+1))


if __name__ == "__main__":
    unittest.main()
