"""Ultra paving: walking heights, treads, dry ponds and the footpaths taken up (src/paving.py)."""
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import zlib

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import paving  # noqa: E402

SQUARE = [[10, 10], [30, 10], [30, 30], [10, 30]]
FLIGHT = [[30, 10], [40, 10], [40, 30], [30, 30]]


def world():
    cells = np.zeros((600, 600), "B")
    cells[40:44, :] = 20                                    # a footpath through the square, 20 cm high
    surf = np.zeros(100, "B")
    surf[33], surf[34] = 1, 3                               # a pond and a carriageway cell at x 12..20, z 12..16
    w = SimpleNamespace(road_surface_tiles={(0, 0): zlib.compress(cells.tobytes())}, hx=0., hy=0., cell=4., ncx=10, ncy=10, chunk=60,
                        surf=surf.tobytes(), hgt=(surf * 0 + 5).tobytes())
    w.th_v = lambda x, y: -.1 * np.maximum(np.asarray(x) - 30, 0)       # falls one in ten east of the square
    w.quay_cut_v = lambda x, y: np.zeros(len(x))
    paving.lay(w, [{"pave": [[SQUARE]]}, {"stairs": {"rise": .15, "rings": [[FLIGHT]]}}])
    return w


class Paving(unittest.TestCase):
    def test_independent_chunk_workers(self):
        from concurrent.futures import ThreadPoolExecutor
        from threading import Barrier
        w = world()
        w.bank = paving.sh.box(0, 0, 6, 40)
        pos = np.array([[(x,.205,20),(x,.205,22),(x+4,.205,20)]
                        for x in (0,8,20,42)],np.float32).reshape(-1,3)
        arrays = pos, np.zeros((len(pos),2),np.float32), np.full((len(pos),4),255,np.uint8)
        tufts = (np.array([[2,0,20],[20,0,20]],np.float32),)
        expected, plants = paving.clear(w,(0,0),arrays,tufts)
        paving.prepare_clear(w)
        barrier = Barrier(4,timeout=10)

        def check():
            local = w._clear_shapes
            shapes = local.area,local.bank,local.exclusion,local.tree
            barrier.wait()
            for _ in range(32):
                result, filtered = paving.clear(w,(0,0),arrays,tufts)
                for actual, ref in zip(result+filtered,expected+plants):
                    np.testing.assert_array_equal(actual,ref)
            return shapes

        with ThreadPoolExecutor(4) as workers:
            tasks = [workers.submit(check) for _ in range(4)]
            for copies in zip(*(task.result() for task in tasks)):
                self.assertEqual(len(set(map(id,copies))),4)

    def test_overlap_digs(self):
        w = world()
        w.qidx = []
        w.qtile, w.qstep, w.qntx, w.qnty = 10, 1., 4, 4
        w.qidx_a = np.full((4, 4), -1, np.int32)
        w.qd = np.empty((0, 11, 11), np.float32)
        w.qcls = np.empty_like(w.qd, np.uint8)
        w.tstep, w.tgrid = 1., np.zeros((40, 40))
        w.th_v = lambda x, y, quay: np.zeros_like(x)
        paving.dig(w, [{"dig": [(SQUARE, -1), (SQUARE, -2)]}])
        self.assertEqual(len(w.qd), 4)
        self.assertEqual(w.qd[w.qidx_a[1, 1], 2, 2], -2)
        self.assertEqual(w.tgrid_low[12, 12], -2)
        self.assertEqual(w.tgrid_low[2, 2], 0)

    def test_cached_tiles(self):
        import os
        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ, SK242_STARTCACHE="1"):
            a, b = world(), world()
            for w in (a, b):
                w.path = folder
                w.manifest_sig = lambda: b"city"
            assets = [{"pave": [[SQUARE]]}]
            with patch.object(paving, "_paving_cells", wraps=paving._paving_cells) as build:
                paving.lay(a, assets, ("v1", assets))
                paving.lay(b, assets, ("v1", assets))
                self.assertEqual(build.call_count, 1)
                self.assertEqual(a.road_surface_tiles, b.road_surface_tiles)
                paving.lay(b, assets, ("v2", assets))
                self.assertEqual(build.call_count, 2)

    def test_separated_walks(self):
        w = world()
        # A distant apron straddles the boundary of two 300 m height tiles.
        apron = [[899, 10], [901, 10], [901, 12], [899, 12]]
        paving.lay(w, [{"pave": [[SQUARE], [apron]]}])
        self.assertNotIn((1, 0), w.road_surface_tiles)
        for tile, col in ((2, 599), (3, 0)):
            cells = np.frombuffer(zlib.decompress(w.road_surface_tiles[tile, 0]), "B").reshape(600, 600)
            self.assertEqual(cells[21, col], paving.LIFT)
            self.assertEqual(cells[24, col], 0)

    def test_heights(self):
        w = world()
        cells = np.frombuffer(zlib.decompress(w.road_surface_tiles[0, 0]), "B").reshape(600, 600)
        self.assertTrue((cells[20:60, 20:60] == paving.LIFT).all())
        self.assertEqual(cells[41, 5], 20)                  # the footpath goes on outside
        x = np.arange(60, 80)
        tops = cells[30, x] / 100 + w.th_v((x + .5) / 2, 0)
        self.assertFalse((cells[20:60, 60:80] == 6).any())  # asphalt
        self.assertTrue((cells[20:60, 60:80] > 0).all())
        self.assertLessEqual(len(np.unique(np.round(tops / .15 - .05))), 8)
        self.assertTrue((np.diff(tops) < .021).all())       # it only steps down

    def test_dry(self):
        w = world()
        self.assertEqual((w.surf[33], w.surf[34], w.hgt[33] & 4), (0, 0, 0))
        self.assertEqual(w.hgt[0] & 4, 4)

    def test_clear(self):
        w = world()
        y = .205
        path = [((x, y, 20), (x, y, 22), (x + 4, y, 20)) for x in (0, 8, 20)]
        lamp = [((20, 0, 20), (20, 4, 20), (20.2, 0, 20))]
        pos = np.array(path + lamp, np.float32).reshape(-1, 3)
        uv = np.zeros((len(pos), 2), np.float32)
        col = np.full((len(pos), 4), 255, np.uint8)
        col[:9, :3] = 161, 155, 141
        (p, u, c), _ = paving.clear(w, (0, 0), (pos, uv, col))
        self.assertEqual(len(p), len(u))
        self.assertEqual(len(p), len(c))
        flat = p.reshape(-1, 3, 3)
        flat = flat[np.ptp(flat[:, :, 1], axis=1) < .01]
        self.assertTrue((flat[:, :, 0] <= 10.001).all())    # nothing of the path is left in the square, the part outside is
        self.assertTrue((flat[:, :, 0] > 8.5).any())
        self.assertTrue((p[:, 1] == 4).any())
        normal = np.cross(flat[:, 1] - flat[:, 0], flat[:, 2] - flat[:, 0])[:, 1]
        self.assertTrue((normal > 0).all())
        # Exercise the indexed and batch paths used by the streamer. Include
        # two unrelated islands outside this chunk and a tuft inside the plaza.
        w.paved = paving.sh.union_all([w.paved,paving.sh.box(-200,0,-180,20),paving.sh.box(600,0,610,4)])
        tufts = (np.array([[2,0,20],[20,0,20]],np.float32),)
        _, filtered = paving.clear(w,(0,0),(pos,uv,col),tufts)
        paving.prepare_clear(w)
        actual, plants = paving.clear(w,(0,0),(pos,uv,col),tufts)
        for a,b in zip(actual,(p,u,c)):
            np.testing.assert_array_equal(a,b)
        np.testing.assert_array_equal(plants[0],filtered[0])
        # A second material can share every position while remaining outside
        # the paving rule. This also covers a wholly excluded input stream.
        excluded = -np.ones_like(uv)
        untouched, _ = paving.clear(w, (0,0), (pos,excluded,col))
        for a,b in zip(untouched,(pos,excluded,col)):
            np.testing.assert_array_equal(a,b)
        mixed = (np.vstack([pos,pos]),np.vstack([excluded,uv]),np.vstack([col,col]))
        actual, _ = paving.clear(w, (0,0), mixed)
        for a,b,raw in zip(actual,(p,u,c),untouched):
            np.testing.assert_array_equal(a,np.vstack([raw,b]))


if __name__ == "__main__":
    unittest.main()
