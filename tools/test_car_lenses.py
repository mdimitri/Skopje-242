"""Check the game mesh and worker paths for vehicles with embedded lamp textures."""
import json
import os
from pathlib import Path
import struct
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import carmesh
import gl3d
import modelpool
import vehicles


def check(name, entry):
    kind = vehicles.IDS.index(name)
    key = entry["key"]
    png = carmesh.lamp_png(key)
    assert png.startswith(b"\x89PNG")
    for detailed, folder in enumerate(("cars", "cars_ultra")):
        os.environ["SK242_CAR_ULTRA"] = str(detailed)
        data = (ROOT / "assets" / folder / (key + ".glb")).read_bytes()
        size = struct.unpack_from("<I", data, 12)[0]
        doc = json.loads(data[20:20 + size])
        view = doc["bufferViews"][doc["images"][0]["bufferView"]]
        start = 28 + size + view["byteOffset"]
        assert data[start:start + view["byteLength"]] == png
        body, wheels, _ = carmesh.load(name)
        body_triangles = sum(len(p) for _, p, _ in body) // 3
        if entry.get("cabin"):
            assert body_triangles <= (5500, 20000)[detailed], (name, folder, body_triangles)
            for _, p, _ in body + wheels:
                a, b, c = p.astype(np.float64).reshape(-1, 3, 3).transpose(1, 0, 2)
                area2 = np.linalg.norm(np.cross(b - a, c - a), axis=1)
                assert np.all(area2 > 1e-10), (name, folder, "collapsed triangle")
        if key == "audi_80":
            assert len(wheels) == 4 and body_triangles == (4866, 20000)[detailed]
            assert abs(carmesh.plate_mounts(name)[1][1] - .48) < .001
        for spec in (("car", kind, 0), ("carlod", kind, 0),
                     ("carbody", kind, 0, [(2.1, .55, -1., 0., .2)], 0., False, "open", "ultra")):
            pos, uv, rgba = modelpool._job(spec)[:3]
            assert np.isfinite(pos).all()
            lens = uv[uv[:, 0] >= 3] - (3, 0)
            assert len(lens) and np.all((lens >= 0) & (lens <= 1))
            if entry.get("cabin"):
                driver = (uv[:, 0] == -1).reshape(-1, 3)
                assert driver.any() and np.array_equal(driver.any(1), driver.all(1)), name
                glass = uv[:, 0] == 2
                assert glass.any() and glass[np.argmax(glass):].all()
                assert np.all(rgba[glass, 3] == 224)
    print(key, "OK")


if __name__ == "__main__":
    for name, entry in carmesh.index().items():
        if entry.get("lamp_texture"):
            check(name, entry)
