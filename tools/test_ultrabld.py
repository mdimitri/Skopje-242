"""Exercise Ultra primitive merging without the local building pack."""
import hashlib
import json
from pathlib import Path
import struct
import sys
from types import SimpleNamespace
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import ultrabld
from world import World


def geometry(last=(2, 1, 0), lighting=True, finishes=None):
    data = bytearray()
    views, accessors = [], []

    def add(values, kind="SCALAR", component=5126):
        raw = np.asarray(values, "<f4" if component == 5126 else "<u4").tobytes()
        views.append(dict(buffer=0, byteOffset=len(data), byteLength=len(raw)))
        data.extend(raw)
        accessors.append(dict(bufferView=len(views)-1, count=len(values), type=kind, componentType=component))
        return len(views)-1

    xyz = add(np.eye(3), "VEC3")
    first = dict(POSITION=xyz, NORMAL=xyz, COLOR_0=xyz, _WINDOW_ID=add([0, 1, 2]))
    second = dict(first, COLOR_0=add(np.ones((3, 3)), "VEC3"), _WINDOW_ID=add([3, 4, 5]))
    prims = [dict(attributes=attrs, indices=add(indices, component=5125))
             for attrs, indices in [(first, (0, 1, 2)), (first, (1, 2, 0)), (second, last)]]
    lights = dict(version=1, attribute="_WINDOW_ID", count=5)
    mesh = dict(primitives=prims, extras=dict(nightLighting=lights))
    if not lighting:
        del mesh["extras"]
        for attrs in (first, second):
            del attrs["_WINDOW_ID"]
    materials = [{"name": name} for name in ("Masonry", "Blue solar glass", "Painted aluminium")]
    for index, prim in enumerate(prims):
        prim["material"] = index
    doc = json.dumps(dict(nodes=[{}], meshes=[mesh], materials=materials, bufferViews=views, accessors=accessors)).encode()
    doc += b" " * (-len(doc) % 4)
    raw = struct.pack("<4sIII4s", b"glTF", 2, 28+len(doc)+len(data), len(doc), b"JSON")
    raw += doc + struct.pack("<I4s", len(data), b"BIN\0") + data
    return ultrabld._geometry(raw, dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest(), triangles=3), finishes)


class UltraPrimitives(unittest.TestCase):
    def test_shared_and_separate_attributes(self):
        pos, _, rgb, idx, lights, _ = geometry()
        self.assertEqual(len(pos), 6)
        np.testing.assert_array_equal(idx, [0, 1, 2, 1, 2, 0, 5, 4, 3])
        np.testing.assert_array_equal(lights[idx], [0, 1, 2, 1, 2, 0, 5, 4, 3])
        np.testing.assert_array_equal(rgb[idx[-3:]], np.ones((3, 3)))

    def test_shared_vertices_keep_distinct_finishes(self):
        finishes = []
        _, _, _, idx, lights, _ = geometry(finishes=finishes)
        self.assertEqual(finishes, [(3, .5), (3, .25), (3, .75)])
        np.testing.assert_array_equal(lights[idx], [0, 1, 2, 1, 2, 0, 5, 4, 3])

    def test_no_lighting(self):
        _, _, _, idx, lights, channel = geometry(lighting=False)
        self.assertIsNone(channel)
        np.testing.assert_array_equal(lights[idx], 0)

    def test_local_index_bounds(self):
        with self.assertRaisesRegex(ValueError, "primitive indices"):
            geometry((3, 1, 0))


class UltraMatches(unittest.TestCase):
    def match(self, boxes, shells):
        def ring(x, z, X, Z):
            return [(x, z), (X, z), (X, Z), (x, Z)]

        buildings = [dict(bb=b, ring=ring(*b)) for b in boxes]
        lod = [((x, 0, z), (X, 10, Z), []) for x, z, X, Z in shells]
        world = SimpleNamespace(buildings=buildings, chunks={(0, 0): dict(lod=lod)})
        return list(ultrabld._matches(world, [("model", dict(ring=ring(0, 0, 60, 40)))]))

    def test_shifted_shell_and_neighbor_inside_original_bounds(self):
        boxes = [(40, 10, 48, 18), (-26, 10, 34, 50)]
        match, = self.match(boxes, boxes)
        self.assertEqual(match[2:5], (1, -26, 10))
        self.assertEqual(match[-1][1], 1)

    def test_clipped_footprint(self):
        boxes = [(0, 0, 55, 37)]
        match, = self.match(boxes, [(-1, -1, 56, 38)])
        self.assertEqual(match[2:5], (0, 0, 0))

    def test_ambiguous_or_missing_shell(self):
        box = (0, 0, 60, 40)
        self.assertFalse(self.match([box], [box, box]))
        self.assertFalse(self.match([box], [(20, 10, 32, 25)]))

    def test_cache_key_ignores_drive_letter_case(self):
        import os
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            sub = Path(tmp) / "osm_1"
            sub.mkdir()
            glb = sub / "osm_1.glb"
            glb.write_bytes(b"glb")
            (sub / "manifest.json").write_text("{}", encoding="utf-8")
            p = os.path.realpath(str(glb))
            alt = (p[0].lower() if p[0].isupper() else p[0].upper()) + p[1:]
            self.assertEqual(ultrabld._key(p), ultrabld._key(alt))
            inv_a = ultrabld._folder_inventory(os.path.realpath(tmp))
            tmp_alt = (os.path.realpath(tmp)[0].lower() if os.path.realpath(tmp)[0].isupper()
                       else os.path.realpath(tmp)[0].upper()) + os.path.realpath(tmp)[1:]
            inv_b = ultrabld._folder_inventory(tmp_alt)
            self.assertEqual(inv_a, inv_b)
            self.assertEqual(ultrabld._key_from_inv(*inv_a[0]), ultrabld._key_from_inv(*inv_b[0]))


class UltraFreestanding(unittest.TestCase):
    def test_freestanding_and_hide_boxes(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            bin_path = Path(tmp) / "dummy.bin"
            # 3 vertices: pos(36B) + uv(24B) + col(12B) = 72B
            pos = np.array([[0, 0, 0], [2, 0, 0], [0, 2, 0]], np.float32)
            uv = np.zeros((3, 2), np.float32)
            col = np.full((3, 4), 255, np.uint8)
            with open(bin_path, "wb") as f:
                pos.tofile(f); uv.tofile(f); col.tofile(f)

            # Two legacy MAT_SOLID triangles: one inside hideBox [270,-5,140,305,35,170], one outside
            legacy_pos = np.array([
                [285, 1, 150], [289, 1, 150], [287, 5, 152],
                [10, 1, 10], [14, 1, 10], [12, 5, 12],
            ], np.float32)
            legacy_uv = np.zeros((6, 2), np.float32)
            legacy_col = np.full((6, 4), 200, np.uint8)

            world = SimpleNamespace(
                chunk=120.0,
                chunks={(2, 1): {"m": {ultrabld.MAT_SOLID: (0, 6)}, "lod": [], "bb": None}},
                buildings=[],
                th_v=lambda xs, zs: np.full(len(xs), 240.0),
                mesh_arrays=lambda off, cnt: (legacy_pos, legacy_uv, legacy_col),
            )
            ring = [[280.0, 145.0], [295.0, 145.0], [295.0, 160.0], [280.0, 160.0]]
            meta = {"elevationMode": "terrain_min", "skirt": False, "hideBoxes": [[270, -5, 140, 305, 35, 170]]}
            rec = (str(bin_path), {str(ultrabld.MAT_GLAZ): (0, 3)}, [280, 0, 145], [295, 22, 160], 22.0,
                   ring, None, 0.0, 0.0, "osm_square_warrior_fountain", None, (), meta)
            n = ultrabld._apply_records(world, [rec], {str(bin_path): str(bin_path)}, {})
            self.assertEqual(n, 1)
            # Check freestanding mesh lifted onto terrain_min (240.0)
            glaz_off, glaz_cnt = world.chunks[(2, 1)]["m"][ultrabld.MAT_GLAZ]
            self.assertEqual(glaz_cnt, 3)
            gpos, _, _ = world._ultra.get(glaz_off)
            self.assertAlmostEqual(float(gpos[:, 1].min()), 240.0, places=3)
            # Check hideBox collapsed only the legacy triangle inside the box
            sol_off, _ = world.chunks[(2, 1)]["m"][ultrabld.MAT_SOLID]
            spos, _, _ = world._ultra.get(sol_off)
            np.testing.assert_array_equal(spos[:3], 0.0)
            np.testing.assert_array_equal(spos[3:], legacy_pos[3:])
            for mm in world._ultra.maps.values():
                mm._mmap.close()
            world._ultra.maps.clear()

    def test_hide_outline_keeps_the_ground(self):
        """An outline removes what stands on the terrain inside it; paving on it and things outside stay."""
        tris = np.array([[[10, 5, 10], [12, 5, 10], [11, 5, 12]],          # deck in the outline
                         [[10, 1.02, 10], [12, 1.02, 10], [11, 1.02, 12]],    # paving in it
                         [[40, 5, 10], [42, 5, 10], [41, 5, 12]]], np.float32)  # deck outside
        pos = tris.reshape(-1, 3).copy()
        virtual = ultrabld._Virtual.__new__(ultrabld._Virtual)
        virtual.w = SimpleNamespace(th_v=lambda xs, zs: np.full(len(xs), 1.0))
        virtual._mask_boxes(pos, [{"ring": [[0, 0], [20, 0], [20, 20], [0, 20]], "above": .1}])
        self.assertTrue((pos[:3] == pos[0]).all())
        np.testing.assert_array_equal(pos[3:], tris[1:].reshape(-1, 3))

    def test_replaced_colliders(self):
        """Posts and lamps of the removed structure go, those outside stay, the asset's own are unbreakable."""
        world = SimpleNamespace(th=lambda x, z: 0.0, posts=[(5, 5, .3, 3.0, 4.0), (6, 6, .3, -1.0, 2.0), (50, 5, .3, 3.0, 4.0), (30, 30, 1., -1., 9.)],
                                lamps=[(5, 5, 4.0), (60, 6, 0.0)])
        ultrabld._replace_posts(world, {"hide": [{"ring": [[0, 0], [20, 0], [20, 20], [0, 20]], "above": .1}],
                                        "dropPosts": [[30, 30, 2.]], "solids": [[7, 7, .3, 3., 4.]]})
        self.assertEqual(world.posts, [(50, 5, .3, 3.0, 4.0), (7, 7, .3, 3., 4., "solid")])
        self.assertEqual(world.lamps, [(60, 6, 0.0)])

    def test_porch_opens_the_outline(self):
        ring = [(0., 0.), (10., 0.), (10., 8.), (0., 8.)]
        for path in ([(3., 0.), (4., 3.), (6., 3.), (7., 0.)], [(7., 0.), (6., 3.), (4., 3.), (3., 0.)]):
            world = SimpleNamespace(buildings=[{"ring": list(ring)}])
            ultrabld._open_porch(world, 0, path)
            self.assertEqual(world.buildings[0]["ring"], [ring[0], (3., 0.), (4., 3.), (6., 3.), (7., 0.), *ring[1:]])
            self.assertIn(0, world.porches)

    def test_enclosing_porch_does_not_add_a_second_wall(self):
        ring = [(0.,0.),(10.,0.),(10.,8.),(0.,8.)]
        w = World.__new__(World)
        w.buildings, w.cg, w.gates = [{"ring":list(ring)}],16.,{}
        ultrabld._open_porch(w,0,[(-1.,-1.),(11.,-1.),(11.,9.),(-1.,9.)])
        self.assertEqual(w.buildings[0]["ring"],ring)
        self.assertEqual(w.open_shells,{0})

    def test_water_under_a_moored_ship(self):
        """The quay cuts spare the ground under a mapped building; a ship moored there floats on the river's own level."""
        w = World.__new__(World)
        w.tstep, w.hx, w.hy, w.tnx, w.tny = 10., 32., 32., 8, 8
        w.tgrid = np.zeros((8, 8), np.float32)
        w.tl = w.tgrid.ravel().tolist()
        w.qstep, w.qtile, w.qntx, w.qnty = 1., 32, 2, 2
        w.qidx_a = np.arange(4, dtype=np.int32).reshape(2, 2)
        w.qidx = w.qidx_a.ravel().tolist()
        w.qd, w.qcls = np.full((4, 33, 33), -5., np.float32), np.ones((4, 33, 33), np.uint8)
        for k, (j, i) in enumerate(((0, 0), (0, 1), (1, 0), (1, 1))):
            y, x = np.mgrid[0:33, 0:33]
            dry = (abs(x+i*32-32) < 9) & (abs(y+j*32-32) < 4)
            w.qd[k][dry], w.qcls[k][dry] = 0., 0
        w.ql = w.qd.ravel().tolist()
        w.cell, w.ncx, w.ncy, w.surf = 8., 8, 8, bytes(64)
        self.assertEqual(w.th(0., 0.), 0.)
        w.flood([(-8, -3), (8, -3), (8, 3), (-8, 3)])
        for x, y in ((0., 0.), (7.5, 2.5), (20., 0.)):
            self.assertAlmostEqual(w.th(x, y), -5.)
        self.assertTrue((w.qcls == 1).all())


if __name__ == "__main__":
    unittest.main()
