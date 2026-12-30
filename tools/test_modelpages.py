"""Cross-process model submission and shared view lifetime."""
import gc
import multiprocessing as mp
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import sys
import unittest

import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
import modelpages


def geometry(n):
    x = np.arange(n*3, dtype=np.float32).reshape(n,3)
    return (x, x[:,:2].copy(), np.ones((n,4),np.uint8)), ("grip",None,0.)


class TestPages(unittest.TestCase):
    def test_views(self):
        context = mp.get_context("spawn")
        p = modelpages.Pages(context,2)
        with ProcessPoolExecutor(2, mp_context=context, initializer=modelpages.attach,
                                 initargs=(p.storage,)) as pool:
            def read(n):
                page = p.free.popleft()
                f = pool.submit(modelpages.publish,geometry,n,page)
                return p.receive(page,f)

            arrays, grip = read(4000)
            self.assertEqual(grip, geometry(1)[1])
            for i in range(3):
                np.testing.assert_array_equal(arrays[i],geometry(4000)[0][i])
            held = arrays[0][1::2]
            self.assertTrue(np.shares_memory(held,np.frombuffer(p.storage,np.uint8)))
            del arrays
            for n in (100, 8000, 100000):
                tmp = read(n)
                np.testing.assert_array_equal(tmp[0][0],geometry(n)[0][0])
                del tmp
                self.assertEqual(len(p.free),1)
            np.testing.assert_array_equal(held,geometry(4000)[0][0][1::2])
            with self.assertRaises(ValueError):
                read(-2)
            self.assertEqual(len(p.free),1)
            del held
            gc.collect()
            self.assertEqual(sorted(p.free),[0,1])


if __name__ == "__main__":
    unittest.main()
