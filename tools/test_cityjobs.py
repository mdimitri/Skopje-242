"""Exercise the shared Windows spawn pool without opening a game window or touching a live world."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import pickle
import sys
import tempfile
from unittest.mock import patch

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import cityjobs
import courtyards
import pathwear
from world import World


def test_pages(folder):
    folder = Path(folder) / "world"
    folder.mkdir()
    w = object.__new__(World)
    w.path, w.chunk, w._manifest_sig = folder, 120, b"test"
    w.hx = w.hy = w.tstep = 1000
    w.tnx = w.tny = 3
    w.tgrid, w.qidx = np.zeros((3, 3)), None
    w.buildings = [dict(bb=(0, 0, 1, 1), area=1, h=2)]
    w.parked, w.trees, w.tree_keep = [], np.empty((0, 4)), np.empty(0, bool)
    w.chunks = {(x * 3, 0): dict(b=[0], m={3: (0, 6)}) for x in range(10)}
    pos = np.array(((0,.2,1), (10,.2,4), (10,.2,1), (0,.2,1), (0,.2,4), (10,.2,4)), "f")
    col = np.array([(*pathwear.TOPS[0],255)] * 6, "B")
    (Path(folder) / "meshes.bin").write_bytes(pos.tobytes() + bytes(6 * 8) + col.tobytes())
    progress = [[], []]
    points = [[], []]
    with cityjobs.workers(3) as pool, ThreadPoolExecutor(2) as threads:
        jobs = [threads.submit(fn, w, lambda n, total, i=i: progress[i].append((n,total)), pool, points[i].append)
                for i, fn in enumerate((courtyards.prepare, pathwear.prepare))]
        assert all(job.result() == len(w.chunks) for job in jobs)
    for events, keys in zip(progress, points):
        assert events == [(i,len(w.chunks)) for i in range(len(w.chunks)+1)]
        assert sorted(keys) == sorted(w.chunks)
    file, index = w._paving
    with file.open("rb") as f:
        for key in w.chunks:
            assert courtyards._read(w, key, check=True)
            f.seek(index[key])
            saved = pickle.load(f)
            expected = pathwear.cook(w, key, pos, col)
            assert all(np.array_equal(a,b) for a,b in zip(saved,expected))
    for fn in (courtyards.prepare, pathwear.prepare):
        assert fn(w, lambda *_: None) == 0


def test_skyline():
    import farview
    import treegen
    from types import SimpleNamespace
    rng = np.random.default_rng(42)
    trees = rng.uniform(0, 200, (12500,4))
    trees[:,2] = 2.
    trees[:,3] = treegen.BUSH_KIND
    buildings = []
    for i in range(-12, 12):
        x = i * 120
        ring = [(x,0),(x+1,0),(x+1,1)]
        buildings.append(dict(bb=(x,0,x+1,1), ring=ring, h=6, v=ring, tri=[0,1,2]))
    view = object.__new__(farview.FarView)
    view.w = SimpleNamespace(chunk=120, buildings=buildings, trees=trees, ground_y=lambda x,y: .1,
                             th_v=lambda x,y: np.zeros_like(x))
    serial = view.root_arrays()
    forest = view.instances
    events = {}
    def count(layer, done, total):
        events.setdefault(layer, []).append((done,total))
    workers = cityjobs.workers
    with patch.object(cityjobs, "workers", lambda _: workers(3)), patch.object(treegen, "CAPTURE_SPECIES", ()):
        parallel = view.root_arrays(on_counts=count)
    assert list(serial) == list(parallel)
    for k in serial:
        assert all(np.array_equal(a,b) for a,b in zip(serial[k],parallel[k]))
    assert all(np.array_equal(a,b) for a,b in zip(forest,view.instances))
    assert set(events) == {"trees","skyline"}
    for series in events.values():
        assert series == sorted(series) and series[0][0] == 0 and series[-1][0] == series[-1][1]


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as folder:
        test_pages(folder)
    test_skyline()
    print("Parallel city loading OK")
