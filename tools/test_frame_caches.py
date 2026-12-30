"""Regression cases for per-frame caches and async actor poses."""
import os
import sys
import unittest
from types import SimpleNamespace as NS
from unittest.mock import Mock, patch

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))
import actors
import marketmoves
import render
import trafficproc
import yardground
from renderer_v2 import submission


class FrameCaches(unittest.TestCase):
    def test_ground_noise(self):
        for x,z in [(-738,-136),(-18,10),(3270,1500)]:
            p = np.arange(256)*.5+.25
            xs,zs = x+p,z+p
            xx,zz = np.meshgrid(xs,zs)
            for i,size in enumerate((9,7.5,2.3,.9),1):
                np.testing.assert_array_equal(yardground.noise(xx,zz,size,i),
                                              yardground._grid_noise(xs,zs,size,i))

    def test_cells(self):
        a,b = NS(x=-.1,y=0),NS(x=0,y=0)
        g = actors._cells_flat([b,a],2.)
        first = actors._near_flat(g,0,0)
        self.assertEqual(first,[a,b])
        self.assertIs(first,actors._near_flat(g,0,0))
        a.x = 8.
        self.assertEqual(first[0].x,8.)
        g = actors._cells_flat([b,a],2.)
        self.assertEqual(actors._near_flat(g,0,0),[b])
        self.assertIsNone(actors._near_flat(g,-3,0))

    def test_uniform_spawn_rings(self):
        rings = trafficproc._SPAWN_X.reshape(4,48)
        np.testing.assert_allclose(rings.mean(axis=1),0.,atol=1e-10)
        np.testing.assert_allclose(2*(rings*rings).mean(axis=1),np.square([190,240,290,340]))

    def test_transaction(self):
        r = NS(ped_detail=1,ped_quality=1,mb=NS(failed=set()),
               frustum=NS(lod_fpx=800,depth=lambda *args:10),_want_model=Mock())
        peds = [(0,0,0,0,a,0,0,0) for a in (0,1)]
        pair = [(0,0,0),(1,1,0)]
        ready = {(0,marketmoves.BASE+5)}
        r._cached_ped = lambda k: True if (k[0],k[2]) in ready else None
        with patch.object(render.modelpool,"_EX",object()):
            tick = lambda: render.Renderer.market_tick(r,peds,pair,5)
            self.assertIsNone(tick())
            ready.update([(0,marketmoves.BASE+4),(1,marketmoves.BASE+marketmoves.STEPS+4)])
            self.assertEqual(tick(),4)
            ready.add((1,marketmoves.BASE+marketmoves.STEPS+5))
            self.assertEqual(tick(),5)

    def test_probe_buffer(self):
        mat = lambda i: NS(shader=NS(id=i))
        c = NS(index={0:0,1:1},bounds=np.zeros((2,4)),model=NS(materials=[mat(1)]),
               _aux={},record=False,bind=Mock(),subdata=Mock(),run=Mock())
        with patch.object(submission,"rl"), patch.object(submission,"buffer",side_effect=[11,12]):
            for i in [2,3,2]:
                submission.City.draw(c,(0,1),mat(i))
            self.assertEqual(c.subdata.call_count,2)
            self.assertEqual(c.run.call_args.args[-1],11)
            submission.City.draw(c,(1,),mat(2))
            self.assertEqual(c.subdata.call_count,3)


if __name__ == "__main__":
    unittest.main()
