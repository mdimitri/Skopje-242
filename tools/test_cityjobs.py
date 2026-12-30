"""Exercise the shared Windows spawn pool without opening a game window or touching a live world."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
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
    for key in w.chunks:
        assert courtyards._read(w, key, check=True)
        saved = pathwear._read(w, key)
        expected = pathwear.cook(w, key, pos, col)
        assert all(np.array_equal(a,b) for a,b in zip(saved,expected))
    for fn in (courtyards.prepare, pathwear.prepare):
        assert fn(w, lambda *_: None) == 0


def test_paving_reuse(folder):
    w = object.__new__(World)
    w.path = Path(folder)/"street"
    w.chunk, w._manifest_sig = 120, b"first"
    w.hx = w.hy = 0
    w.tstep, w.tnx, w.tny = 10, 64, 4
    w.tgrid, w.qidx = np.zeros((4, 64)), None
    keys = [(0, 0), (1, 0), (4, 0)]

    def bake(offset, end=118):
        w.path.mkdir(exist_ok=True)
        w.chunks = {}
        with (w.path/"meshes.bin").open("wb") as f:
            f.write(bytes(offset))
            for key, x, X in zip(keys, (end, 120, 480), (120, 122, 482)):
                w.chunks[key] = {"m": {3: (f.tell(), 6)}}
                pos = np.array(((x,.2,1), (X,.2,4), (X,.2,1), (x,.2,1), (x,.2,4), (X,.2,4)), "f")
                col = np.array([(*pathwear.TOPS[0],255)] * 6, "B")
                f.write(pos.tobytes() + bytes(6 * 8) + col.tobytes())
        (w.path/"terrain.pkl").write_bytes(w.tgrid.tobytes())

    def check(expected):
        made = []
        assert pathwear.prepare(w, lambda *_: None, point=made.append) == len(expected)
        assert sorted(made) == expected

    bake(0)
    check(keys)
    with patch.object(pathwear, "_signatures", side_effect=AssertionError), \
            patch.object(pathwear.yardground, "save", side_effect=AssertionError):
        check([])
    w.path.rename(Path(folder)/"old")
    w._manifest_sig = b"replacement"
    bake(24)
    check([])
    bake(48, 119)
    check(keys[:2])  # the neighbouring chunk sees a different seam
    w.tgrid[0, 48] = .01
    bake(72, 119)
    check(keys[2:])
    page = w._paving[0]/pathwear._page(keys[0])
    page.write_bytes(page.read_bytes()[:8])
    assert pathwear._read(w, keys[0]) is None
    check(keys[:1])
    page.unlink()
    check(keys[:1])
    check([])


def test_shells():
    import skyline
    from types import SimpleNamespace
    wall = np.array([[0,0,0],[1,0,0],[1,7,0],[0,0,0],[1,7,0],[0,7,1]],np.float32)
    pos = np.vstack([np.zeros((3,3),np.float32),wall,[[0,7,0],[1,7,0],[0,7,1]]])
    uv = np.arange(24,dtype=np.float32).reshape(-1,2)
    color = np.arange(48,dtype=np.uint8).reshape(-1,4)
    chunk = {"m":{7:(0,12),2:(0,12)},"lod":[(None,None,[(7,3,6),(2,9,3),(18,0,3)])]}
    world = SimpleNamespace(chunks={(0,0):chunk},buildings=[{"bb":(0,0,1,1)},{"bb":(1,1,3,3)}],
                            mesh_arrays=lambda *_:(pos,uv,color))
    (p,u,c),missing = skyline.shells(world,(0,0),[0,1])
    assert missing == [1]
    np.testing.assert_array_equal(p,pos[3:])
    np.testing.assert_array_equal(u,uv[3:])
    np.testing.assert_array_equal(c[:,:3],color[3:,:3])
    np.testing.assert_array_equal(c[:,3],[248]*6+[253]*3)
    # Ambiguous ownership cannot replace either source footprint.
    world.buildings[1]=world.buildings[0]
    assert skyline.shells(world,(0,0),[0,1])==(None,[0,1])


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
        test_paving_reuse(folder)
    test_shells()
    test_skyline()
    print("Parallel city loading OK")
