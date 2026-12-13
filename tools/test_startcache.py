"""The saved start-up results (src/startcache.py) give exactly the world that a start without them computes.
    .runtime\\venv\\Scripts\\python.exe tools/test_startcache.py [world folder]"""
import os
import random
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, "src"), ROOT]
import numpy as np   # noqa: E402
import actors   # noqa: E402
import night   # noqa: E402
import world as W   # noqa: E402

path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "data", "cache", "world")


def state(cache, lean=False):
    os.environ["SK242_STARTCACHE"] = "1" if cache else "0"
    w = W.World(path, lean=lean)
    out = {k: getattr(w, k) for k in ("out", "walk_out", "main", "drive_cells", "walk_cells", "dgrid", "pg2", "median_cells")}
    if lean:
        w.ensure_points()
        w.drop_signs_on_asphalt()
    else:
        out["cgrid"] = w.cgrid
        sim = actors.Sim(w, random.Random(1), 0, 0)
        out["doors"] = night.Night(w).doors
        out["heights"] = [b["h"] for b in w.buildings]
        out["bad"] = sim.w is not w
        out["meshes"] = sorted((k, [tuple(map(np.ndarray.tobytes, map(np.ascontiguousarray, w.mesh_arrays(*m)))) for m in [v]])
                               for k, v in ((k, v) for k, v in enumerate(m for c in w.chunks.values() for m in c["m"].values() if m[0] >= 1 << 44)))
    out["dropped"] = w._signs_dropped
    out["keep"] = w.tree_keep.tobytes()
    out["pgrid"] = {k: sorted(v) for k, v in w.pgrid.items() if v}
    out["broken"] = w.broken, w.broken_extra, w.broken_ver, [f[:8] + f[9:] for f in w.fallen], {k: v[0] for k, v in w.tree_state.items()}
    return out


bad = 0
for lean in (False, True):
    state(True, lean)                                     # makes the files if they are missing
    a, b = state(False, lean), state(True, lean)
    for k in a:
        same = a[k] == b[k]
        bad += not same
        print(("ok  " if same else "DIFF"), "lean" if lean else "full", k, len(a[k]) if hasattr(a[k], "__len__") else a[k])
sys.exit(bool(bad))
