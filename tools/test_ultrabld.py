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


if __name__ == "__main__":
    unittest.main()
