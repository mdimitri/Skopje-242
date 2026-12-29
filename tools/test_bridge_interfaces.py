"""Bridge approach, deck geometry and lane-marking regressions."""
import math
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

import numpy as np
from shapely import STRtree
from shapely.geometry import LineString, Point, Polygon
from shapely.ops import unary_union

sys.path.insert(0, str(Path(__file__).resolve().parent))
import junction_net as jn
import roads3d
import underpass
from roads_candidate import build_tile
from roads_designer import deck_feet, drape_feet


def edge(a, b, points, **tags):
    return dict(a=a, b=b, pts=points, len=LineString(points).length, w=7.0,
                drive=True, walk=True, bridge=True, road=0, ow=False,
                cls="primary", lanes=2, **tags)


class BridgeInterfaces(unittest.TestCase):
    def test_solid_stops_at_drawn_top_and_does_not_block_a_walking_deck(self):
        import autocollide
        import tempfile
        wall = np.array([(0, 0, 0), (1, 0, 0), (1, 2, 0),
                         (0, 0, 0), (1, 2, 0), (0, 2, 0)], dtype=np.float32)
        path = edge(1, 2, [(5, 0), (12, 0)])
        path.update(drive=False, w=2)
        with tempfile.TemporaryDirectory() as folder:
            file = Path(folder) / "mesh.bin"
            np.vstack([wall, wall + (6, 0, 0)]).astype(np.float32).tofile(file)
            extra, _ = autocollide.run(file, {(0, 0): {"m": {3: (0, 12)}}},
                                       [], [], lambda x, y: 0., [path])
        self.assertEqual(len(extra), 1)
        self.assertEqual(extra[0][4:], (2., "solid"))

    def test_inside_stair_rail_stops_before_the_next_flight(self):
        import furniture
        walk = edge(0, 1, [(-15, 0), (0, 0)])
        stair = edge(1, 2, [(0, 0), (0, -4)])
        walk.update(drive=False, w=2.2)
        stair.update(drive=False, w=2.)
        ends = furniture._walk_rail_ends([walk, stair])
        self.assertAlmostEqual(ends[0, (0, 0)], 1.)
        self.assertAlmostEqual(ends[1, (0, 0)], -1.1)

    def test_open_guard_has_a_raised_walk_and_solid_outer_edge(self):
        e = edge(0, 1, [(0, 0), (20, 0)], open_rail=True)
        d = dict(e=e, ln=LineString(e["pts"]), hw=3.5, per=1)
        deck = SimpleNamespace(at=lambda x, y: (7, x, abs(y)))
        m = jn.port_decks([d], [d], 0, 0, {0: deck}, None)
        self.assertTrue(m.bridge_walks and m.median_posts)
        self.assertAlmostEqual(max(p[1] for p in m.P), 8.235)
        self.assertTrue(all(abs(p[1]) > 5.8 and abs(p[4]-8.235) < .001 for p in m.median_posts))

    def test_deck_has_no_pavement_or_collision_across_side_entry(self):
        e = edge(0, 1, [(0, 0), (30, 0)], side_entry=(1, -1))
        d = dict(e=e, ln=LineString(e["pts"]), hw=3.5, per=1)
        deck = SimpleNamespace(at=lambda x, y: (7, x, abs(y)))
        m = jn.port_decks([d], [d], 100, -50, {0: deck}, None)
        self.assertTrue(m.bridge_walks and m.median_posts)
        for ax, ay, bx, by, ha, hb, hw in m.bridge_walks:
            self.assertAlmostEqual(ha, 7.205)
            self.assertAlmostEqual(hb, 7.205)
            self.assertAlmostEqual(hw, -1.075)
            self.assertTrue(ay < -50 or bx <= 121)
        for x, y, radius, lo, hi, tag in m.median_posts:
            self.assertTrue(y < -50 or x <= 121)
            self.assertGreater(abs(y + 50) - radius, 3.5)
            self.assertEqual(tag, "solid")
        self.assertTrue(any(x > 129 for x, *_ in m.median_posts))

    def test_rail_embankment_keeps_the_footbridge_landing_clear(self):
        foot = edge(1, 2, [(0, 0), (12, 0)])
        foot.update(drive=False, w=2)
        clear = roads3d.pier_exclusion([foot], 2.4, protect_walk_decks=True)
        self.assertTrue(clear(13, 1, .3))
        self.assertFalse(clear(16, 1, .3))

    def test_rail_column_tests_the_footing_not_just_the_shaft(self):
        import rail
        radii = []

        def blocked(x, z, radius):
            radii.append(radius)
            return radius >= math.hypot(.75, .75)

        _, posts, _ = rail.viaduct(None, [(0, 0), (90, 0)], lambda x, y: 0,
                                   blocked, lambda x, y: True)
        self.assertTrue(radii)
        self.assertFalse(posts)

    def test_shared_service_aisle_width_survives_splitting(self):
        from roadvault.road_inference import normalize_ways
        from roadvault.road_candidate import road_edge
        way = dict(id=1464176670, nodes=[1, 2, 3], geometry=[{}, {}, {}], tags={"highway": "service"})
        parts, _ = normalize_ways([way], {2})
        self.assertEqual(len(parts), 2)
        for part in parts:
            self.assertEqual(road_edge(part, [(0, 0), (10, 0)]).section["w"], 5.5)
            part["tags"]["width"] = "4.7"
            self.assertEqual(road_edge(part, [(0, 0), (10, 0)]).section["w"], 4.7)

    def test_returning_aisle_forms_three_arms_without_another_way(self):
        from roadvault.road_inference import normalize_ways
        way = dict(id=1, nodes=[1, 2, 3, 4, 5, 2], geometry=[{}]*6, tags={"highway": "service"})
        parts, _ = normalize_ways([way], set())
        self.assertEqual([p["nodes"] for p in parts], [[1, 2], [2, 3, 4, 5], [5, 2]])

    def test_pier_keeps_plinth_off_paths_and_lower_streets(self):
        road = edge(1, 2, [(0, 0), (12, 0)])
        road.update(bridge=False, sidewalk_sides=(True, True))
        path = dict(road, pts=[(0, 20), (12, 20)], drive=False, w=2)
        tunnel = dict(road, pts=[(0, 40), (12, 40)], tunnel=True)
        deck = dict(road, pts=[(0, 60), (12, 60)], bridge=True)
        blocked = roads3d.pier_exclusion([road, path, tunnel, deck], 2.4)
        self.assertTrue(blocked(5, 7.1, 0.9))
        self.assertFalse(blocked(5, 8, 0.9))
        self.assertTrue(blocked(5, 22, 0.9))
        self.assertTrue(blocked(5, 40, 0.9))
        self.assertFalse(blocked(5, 60, 0.9))

    def test_pier_moves_mesh_and_post_together_and_avoids_existing_footing(self):
        from unittest.mock import patch
        deck = SimpleNamespace(pts=[(0, 0), (36, 0)], cum=[0, 36], len=36, hw=2, h=[7, 7])
        posts = [(16, 0, 0.9, -1, 6)]
        with patch.object(roads3d, "PIER_SKIP", lambda x, y, r: x == 18), patch.object(roads3d, "_pier") as mesh:
            roads3d._piers(None, posts, deck, None)
        self.assertEqual(len(posts), 2)
        self.assertEqual(posts[1][:2], (20, 0))
        self.assertEqual(mesh.call_count, 3)
        for call in mesh.call_args_list:
            self.assertEqual(call.args[1:3], posts[1][:2])

    def test_short_bank_extension_is_paved_to_the_next_deck(self):
        terrain = SimpleNamespace(h=lambda x, y: np.zeros_like(x))
        deck = SimpleNamespace(at=lambda x, y: (0.03, x, abs(y)))
        for length in (0.90, 1.11, 1.36):
            for reverse in (False, True):
                bank = edge(0, 1, [(-30, 0), (0, 0)])
                bank.update(bridge=False, road=1)
                piece = edge(2, 1, [(length, 0), (0, 0)]) if reverse else edge(1, 2, [(0, 0), (length, 0)])
                foot, = deck_feet([bank, piece], {0: deck}, terrain)
                self.assertEqual(foot["pts"], piece["pts"])
                self.assertEqual(foot["b" if reverse else "a"], 1)
                self.assertTrue(foot["flat"])
                self.assertFalse(foot["bridge"])
                self.assertNotIn("span", piece)
                self.assertTrue(piece["bridge"])

    def test_explicit_lower_layer_becomes_underpass_only_below_crossing_deck(self):
        bridge = dict(bridge=True, drive=True, layer=2, nodes=[1, 2], pts=[(-10, 0), (10, 0)])
        lower = dict(bridge=False, drive=True, layer=-1, nodes=[3, 4], pts=[(0, -8), (0, 8)])
        untagged = dict(lower, layer=0)
        nearby = dict(lower, pts=[(15, -8), (15, 8)])
        shared_junction = dict(lower, nodes=[1, 4])
        underpass.infer_layered_underpasses([bridge, lower, untagged, nearby, shared_junction])
        self.assertTrue(lower["tunnel"])
        self.assertFalse(any(road.get("tunnel") for road in (untagged, nearby, shared_junction)))

    def test_candidate_draws_grounded_bridge_approach(self):
        ground = edge(0, 1, [(-30, 0), (0, 0)])
        ground.update(bridge=False, road=1)
        bridge = edge(1, 2, [(0, 0), (100, 0)])
        deck = SimpleNamespace(at=lambda x, y: (max(0, x - 10) * 0.05, x, abs(y)))
        terrain = SimpleNamespace(h=lambda x, y: np.zeros_like(x))
        feet = deck_feet([ground, bridge], {0: deck}, terrain)
        self.assertEqual(bridge["span"], (10.0, 100.0))
        self.assertEqual(feet[0]["pts"], [(0.0, 0.0), (10.0, 0.0)])
        way = dict(id=10, nodes=[100, 101], tags=dict(highway="primary", lanes="2", width="7"))
        line = LineString(ground["pts"])
        source = SimpleNamespace(features=[("road", way, line)], index=STRtree([line]),
                                 road_ids=[20, 10], node_ids={0: 100, 1: 101, 2: 102},
                                 originals={10: 10}, tags={10: way["tags"], 20: way["tags"]},
                                 sites=[], relations=[])
        mesh = build_tile(source, [ground, bridge, *feet], 0, 0, 120)
        triangles = np.asarray(mesh.P).reshape(-1, 3, 3)
        asphalt = unary_union([Polygon(t[:, [0, 2]]) for t in triangles if np.allclose(t[:, 1], 0)])
        for x in (-1, 0, 5, 9.99):
            self.assertTrue(asphalt.covers(Point(x, 0)), x)
        self.assertFalse(asphalt.covers(Point(20, 0)))

    def test_rising_bridge_mouth_follows_the_deck_instead_of_flat_terrain(self):
        ground = edge(0, 1, [(-30, 0), (0, 0)])
        ground["bridge"] = False
        bridge = edge(1, 2, [(0, 0), (100, 0)])
        deck = SimpleNamespace(at=lambda x, y: (x * 0.1, x, abs(y)))
        terrain = SimpleNamespace(h=lambda x, y: np.zeros_like(x))
        feet = deck_feet([ground, bridge], {0: deck}, terrain)
        self.assertEqual(bridge["span"], (2.0, 100.0))
        points = np.array([[[0, 0, -3.5], [2, 0, 3.5], [1, 0, 0]],
                           [[-1, 0, 0], [3, 0, 0], [1, 0, 20]]], dtype=float)
        drape_feet(points, feet, {0: deck}, terrain, 0, 0)
        np.testing.assert_allclose(points[:, :, 1], [[0, 0.2, 0.1], [0, 0, 0]])

    def test_sloping_surface_and_paint_follow_runtime_widths(self):
        e = edge(0, 1, [(0, 0), (30, 0)], directional_lanes=(2, 1))
        e.update(w=10.5, lanes=3, span=(0, 30))
        d = dict(e=e, ln=LineString(e["pts"]), hw=5.25, per=2)
        deck = SimpleNamespace(at=lambda x, y: (x * 0.1 + 10, x, abs(y)))
        mesh = jn.port_decks([d], [d], 0, 0, {0: deck}, None)
        points = np.asarray(mesh.P)
        n = int(30 / 0.75)
        surface = points[:n * 6]
        np.testing.assert_allclose(surface[:, 1], 10.06 + surface[:, 0] * 0.1)
        paint = points[np.isclose(points[:, 1], 10.08 + points[:, 0] * 0.1)]
        # Forward lane divider at +1.75 m, asymmetric centre divider at -1.75 m.
        for offset in (1.675, 1.825, -1.665, -1.555, -1.945, -1.835):
            self.assertTrue(np.any(np.isclose(paint[:, 2], offset)), offset)

    def test_stacked_bridges_do_not_share_a_median(self):
        a = edge(0, 1, [(0, 0), (30, 0)])
        a.update(ow=True)
        b = dict(a, pts=[(0, 10), (30, 10)], road=1)
        da = dict(e=a, ln=LineString(a["pts"]), hw=3.5, per=2)
        db = dict(e=b, ln=LineString(b["pts"]), hw=3.5, per=2)
        decks = {i: SimpleNamespace(at=lambda x, y, h=h: (h, x, abs(y))) for i, h in ((0, 10), (1, 20))}
        alone = jn.port_decks([da], [da], 0, 0, decks, None)
        stacked = jn.port_decks([da, db], [da], 0, 0, decks, None)
        np.testing.assert_allclose(alone.P, stacked.P)

    def test_no_barrier_on_a_merging_deck(self):
        main = edge(0, 1, [(0, 0), (60, 0)])
        ramp = edge(2, 3, [(0, -20), (60, 0)])
        ramp["road"] = 1
        both = [dict(e=e, ln=LineString(e["pts"]), hw=3.5, per=1) for e in (main, ramp)]
        decks = {i: SimpleNamespace(at=lambda x, y: (10.0, x, abs(y))) for i in (0, 1)}
        twin = roads3d.Twin([main, ramp], decks)
        for d, other in (both, both[::-1]):
            P = np.asarray(jn.port_decks(both, [d], 0, 0, decks, None).P).reshape(-1, 3, 3)
            raised = P[P[:, :, 1].max(1) > 10.1].mean(1)           # kerbs, pavements, parapets
            inside = [p for p in raised if 1 < other["ln"].project(Point(p[0], p[2])) < other["ln"].length - 1
                      and other["ln"].distance(Point(p[0], p[2])) < 3.0]
            self.assertEqual(len(inside), 0)
            self.assertGreater(len(raised), 0)
        self.assertTrue(twin.on_deck(50.0, 0.0, 10.0, 0))
        self.assertFalse(twin.on_deck(50.0, 0.0, 20.0, 0))

    def test_split_edges_of_one_bridge_do_not_form_a_twin(self):
        a = edge(0, 1, [(0, 0), (10, 0)])
        a["ow"] = True
        b = dict(a, pts=[(10, 0), (20, 0)])
        da = dict(e=a, ln=LineString(a["pts"]), hw=3.5, per=2)
        db = dict(e=b, ln=LineString(b["pts"]), hw=3.5, per=2)
        decks = {0: SimpleNamespace(at=lambda x, y: (10, x, abs(y)))}
        alone = jn.port_decks([da], [da], 0, 0, decks, None)
        split = jn.port_decks([da, db], [da], 0, 0, decks, None)
        np.testing.assert_allclose(alone.P, split.P)

    def test_port_decks_leaves_open_span_clear_above_2_2m(self):
        # A 5.2 m clearance overpass/river bridge must NOT emit solid concrete walls down to ground (no dams/underpass blocks).
        e = edge(0, 1, [(0, 0), (60, 0)])
        e.update(span=(0, 60))
        d = dict(e=e, ln=LineString(e["pts"]), hw=3.5, per=1)
        deck = SimpleNamespace(at=lambda x, y: (5.2 * np.sin(np.pi * x / 60.0), x, abs(y)))
        terrain = SimpleNamespace(h=lambda x, y: np.zeros_like(x))
        mesh = jn.port_decks([d], [d], 0, 0, {0: deck}, terrain)
        pts = np.asarray(mesh.P)
        mid = pts[(pts[:, 0] > 20.0) & (pts[:, 0] < 40.0)]
        self.assertGreater(len(mid), 0)
        # All mid-span geometry must stay at or above the deck underside (H - 1.1 >= 3.3 m), never dropping to y <= 1.0 m
        self.assertTrue(np.all(mid[:, 1] > 2.5), f"Solid wall dropped into open span: min y={mid[:, 1].min():.2f}")

    def test_underpass_smooth_mask_removes_isolated_wall_shards(self):
        raw = [True] * 20 + [False] * 4 + [True] * 20
        cleaned = underpass._smooth_mask(raw, min_solid=12, min_open=8)
        self.assertTrue(np.all(cleaned))

    def test_candidate_paves_demoted_bridge_ramps_nonzero_layers_and_split_bridge_approaches(self):
        # 1) Demoted bridge ramp (raw OSM bridge=yes, layer=1; cooked bridge=False) -> Kiro Gligorov / Avtokomanda
        demoted = edge(0, 1, [(-40, 0), (0, 0)])
        demoted.update(bridge=False, tunnel=False, road=0, ow=True, cls="tertiary_link", w=6.5, lanes=2)
        # 2) Split bridge approach: same OSM road=1 has a bridge=True span AND a bridge=False ground approach -> 8-mi Septemvri / Momin Potok
        split_ground = edge(1, 2, [(0, 0), (40, 0)])
        split_ground.update(bridge=False, tunnel=False, road=1, ow=True, cls="tertiary", w=6.5, lanes=2)
        split_bridge = edge(2, 3, [(40, 0), (80, 0)])
        split_bridge.update(bridge=True, tunnel=False, road=1, ow=True, cls="tertiary", w=6.5, lanes=2)
        # 3) Nonzero-layer ground road (raw OSM layer=1, no bridge/tunnel) -> Aleksandar Makedonski
        layered = edge(4, 5, [(-20, 25), (20, 25)])
        layered.update(bridge=False, tunnel=False, road=2, ow=True, cls="tertiary", w=6.5, lanes=2)
        # 4) Tunnel must remain excluded from ground candidate
        tun = edge(6, 7, [(-20, -25), (20, -25)])
        tun.update(bridge=False, tunnel=True, road=3, ow=True, cls="tertiary", w=6.5, lanes=2)
        split_line = LineString([(0, 0), (80, 0)])
        source = SimpleNamespace(
            features=[("road", dict(id=101, nodes=[201, 202, 203], tags=dict(highway="tertiary", oneway="yes", lanes="2")), split_line)],
            index=STRtree([split_line]),
            road_ids=[100, 101, 102, 103],
            node_ids={0: 200, 1: 201, 2: 202, 3: 203, 4: 204, 5: 205, 6: 206, 7: 207},
            originals={101: 101},
            tags={
                100: dict(highway="tertiary_link", bridge="yes", layer="1", oneway="yes", lanes="2"),
                101: dict(highway="tertiary", oneway="yes", lanes="2"),
                102: dict(highway="tertiary", layer="1", oneway="yes", lanes="2"),
                103: dict(highway="tertiary", tunnel="yes", layer="-1", oneway="yes", lanes="2"),
            },
            sites=[], relations=[],
        )
        mesh = build_tile(source, [demoted, split_ground, split_bridge, layered, tun], 0, 0, 120)
        triangles = np.asarray(mesh.P).reshape(-1, 3, 3)
        asphalt = unary_union([Polygon(t[:, [0, 2]]) for t in triangles if np.allclose(t[:, 1], 0)])
        # Demoted ramp, split ground approach, and nonzero-layer road must all have asphalt; bridge span & tunnel must not
        self.assertTrue(asphalt.covers(Point(-20, 0)), "Demoted bridge ramp missing asphalt")
        self.assertTrue(asphalt.covers(Point(20, 0)), "Split bridge ground approach missing asphalt")
        self.assertTrue(asphalt.covers(Point(0, 25)), "Nonzero-layer ground road missing asphalt")
        self.assertFalse(asphalt.covers(Point(60, 0)), "Bridge span should not be paved by ground candidate")
        self.assertFalse(asphalt.covers(Point(0, -25)), "Tunnel should not be paved by ground candidate")

    def test_make_deck_has_no_6m_step_kink(self):
        import terrain as terrain_mod
        # 44 m bridge over a 2.5 m river dip: previously had a 25%+ V-kink at s=6 m and s=38 m
        T = terrain_mod.flat(100, 100)
        # Carve a smooth river dip between x=14 and x=30
        xs = np.linspace(-100, 100, T.nx)
        for ix, xv in enumerate(xs):
            if 12 <= xv <= 32:
                T.g[:, ix] = -2.5 * math.sin(math.pi * (xv - 12.0) / 20.0)
        dk = terrain_mod.make_deck(T, {"pts": [(0.0, 0.0), (44.0, 0.0)]}, lambda x, y: 0.0, 6.0)
        hs = np.asarray(dk.h)
        cum = np.asarray(dk.cum)
        gs = np.diff(hs) / np.diff(cum)
        brk = float(np.max(np.abs(np.diff(gs))))
        self.assertLess(brk, 0.04, f"Inner grade break too sharp: {brk:.1%}")

    def test_demote_flat_culverts_flattens_intersection_culvert_only(self):
        import ramps
        import terrain as terrain_mod
        T = terrain_mod.flat(100, 100)
        flat_culv = dict(pts=[(0.0, 0.0), (10.0, 0.0)], nodes=[1, 2], w=6.5, drive=True, walk=True, bridge=True, layer=1)
        cross_br = dict(pts=[(40.0, 0.0), (50.0, 0.0)], nodes=[3, 4], w=6.5, drive=True, walk=True, bridge=True, layer=1)
        under_rd = dict(pts=[(45.0, -10.0), (45.0, 10.0)], nodes=[5, 6], w=6.5, drive=True, walk=True, bridge=False, layer=0)
        ramps.demote_flat_culverts([flat_culv, cross_br, under_rd], T, log=lambda *a: None)
        self.assertFalse(flat_culv["bridge"])
        self.assertTrue(cross_br["bridge"])

    def test_extend_over_cuttings_lifts_bridge_end_out_of_underpass_pit(self):
        import ramps
        import terrain as terrain_mod
        T = terrain_mod.flat(100, 100)
        # Simulate a -4 m cutting covering x in [15, 25]
        cut_posts = {(int(x + 100), int(y + 100)): -4.0 for x in range(15, 26) for y in range(-15, 16)}
        ramps.merge_posts(T, cut_posts, 100, 100)
        br = dict(pts=[(0.0, 0.0), (20.0, 0.0)], nodes=[1, 2], w=6.5, drive=True, walk=True, bridge=True, layer=1)
        cont = dict(pts=[(20.0, 0.0), (50.0, 0.0)], nodes=[2, 3], w=6.5, drive=True, walk=True, bridge=False, layer=0)
        out = ramps.extend_over_cuttings([br, cont], T, [], log=lambda *a: None)
        bridges = [r for r in out if r["bridge"]]
        max_x = max(p[0] for r in bridges for p in r["pts"])
        self.assertGreaterEqual(max_x, 28.0, f"Bridge did not extend past cutting: max_x={max_x}")

    def test_port_decks_smooth_parapet_and_mitered_joint(self):
        # Noisy terrain G underneath an elevated bridge must NOT cause stair-stepped parapet heights.
        e = edge(0, 1, [(0, 0), (30, 0)])
        e.update(span=(0, 30))
        d = dict(e=e, ln=LineString(e["pts"]), hw=3.5, per=1)
        deck = SimpleNamespace(at=lambda x, y: (4.0, x, abs(y)))
        # Jagged 0..3.5 m oscillating terrain underneath
        terrain = SimpleNamespace(h=lambda x, y: 1.75 + 1.75 * np.sin(np.asarray(x) * 1.5))
        mesh = jn.port_decks([d], [d], 0, 0, {0: deck}, terrain)
        pts = np.asarray(mesh.P)
        # Mid-span outer parapet top sits at constant yA + 1.05 = 5.11 despite noisy terrain below
        mid_top = pts[(pts[:, 0] > 7.0) & (pts[:, 0] < 23.0) & (pts[:, 1] > 4.6)]
        self.assertGreater(len(mid_top), 0)
        self.assertLess(float(mid_top[:, 1].max() - mid_top[:, 1].min()), 0.02,
                        "Parapet top stair-stepped with noisy terrain")

    def test_fork_and_tunnel_keep_the_grade_across_their_full_width(self):
        import road_grade
        import terrain
        T = terrain.flat(2000, 1100)
        T.g[:] = np.linspace(-1100, 1100, T.ny)[:, None] * .16
        ramp = edge(1, 2, [(1867, -224), (1840, -228), (1760, -260)])
        ramp.update(bridge=False, tunnel=False)
        cut = edge(3, 4, [(412, 946), (400, 966)])
        cut.update(bridge=False, tunnel=True, road=1)
        road_grade.finish_approaches(T, [ramp, cut], [{"id": 173074807}, {"id": 1570422421}], {})
        self.assertLess(abs(T.hs(1840, -231) - T.hs(1840, -225)), .05)
        for side in (-1, 1):
            self.assertLess(abs(T.hs(405 + side*6.93, 965 + side*4) - T.hs(405, 965)), .05)
        self.assertLess(abs(T.hs(1840, -240) - T.hs(1840, -233)), .05)
        self.assertAlmostEqual(T.hs(1840, -250), -.16 * 250, places=3)

    def test_road_grade_levels_hillside_roadbed_and_respects_buildings(self):
        import road_grade
        import terrain as terrain_mod
        T = terrain_mod.flat(100, 100)
        # 40% cross-slope hillside along y (z = 0.4 * y)
        ys = np.linspace(-100, 100, T.ny)
        for iy, yv in enumerate(ys):
            T.g[iy, :] = 0.4 * yv
        e = edge(0, 1, [(-40.0, 0.0), (40.0, 0.0)])
        e.update(bridge=False, tunnel=False, w=7.0)
        bld = np.zeros((200, 200), dtype=np.uint8)
        bld[104:112, 95:105] = 1  # building right beside the road at (x in [-5, 5], y in [4, 12])
        h_bld_before = T.hs(0.0, 8.0)
        st = road_grade.grade_roads(T, [e], {}, [], bld, None, 1.0, 100.0, 100.0, log=lambda *a: None)
        self.assertGreater(st["posts"], 0)
        # Cross-slope across the carriageway at x=20 should be dramatically reduced from 40% to < 6%
        camber_after = abs(T.hs(20.0, 3.5) - T.hs(20.0, -3.5)) / 7.0
        self.assertLess(camber_after, 0.06, f"Hillside roadbed still tilted: {camber_after:.1%}")
        # Longitudinal grade along the road passing the building must stay smooth (no 1 m cliff step)
        hs_long = np.array([T.hs(float(x), 0.0) for x in range(-30, 31, 2)])
        max_long_brk = float(np.max(np.abs(np.diff(np.diff(hs_long) / 2.0))))
        self.assertLess(max_long_brk, 0.05, f"Longitudinal grade break near building: {max_long_brk:.1%}")
        # Building post untouched
        self.assertAlmostEqual(T.hs(0.0, 8.0), h_bld_before, places=3)


if __name__ == "__main__":
    unittest.main()
