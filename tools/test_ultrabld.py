"""Exercise Ultra primitive merging without the local building pack."""
import hashlib
import json
from pathlib import Path
import struct
import sys
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import ultrabld


def geometry(last=(2, 1, 0)):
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
    doc = json.dumps(dict(nodes=[{}], meshes=[mesh], bufferViews=views, accessors=accessors)).encode()
    doc += b" " * (-len(doc) % 4)
    raw = struct.pack("<4sIII4s", b"glTF", 2, 28+len(doc)+len(data), len(doc), b"JSON")
    raw += doc + struct.pack("<I4s", len(data), b"BIN\0") + data
    return ultrabld._geometry(raw, dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest(), triangles=3))


class UltraPrimitives(unittest.TestCase):
    def test_shared_and_separate_attributes(self):
        pos, _, rgb, idx, lights, _ = geometry()
        self.assertEqual(len(pos), 6)
        np.testing.assert_array_equal(idx, [0, 1, 2, 1, 2, 0, 5, 4, 3])
        np.testing.assert_array_equal(lights[idx], [0, 1, 2, 1, 2, 0, 5, 4, 3])
        np.testing.assert_array_equal(rgb[idx[-3:]], np.ones((3, 3)))

    def test_local_index_bounds(self):
        with self.assertRaisesRegex(ValueError, "primitive indices"):
            geometry((3, 1, 0))


if __name__ == "__main__":
    unittest.main()
