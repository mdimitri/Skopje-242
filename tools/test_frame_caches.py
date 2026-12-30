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
    def test_flying_over_courtyard(self):
        # Cooks have attached utensils and no player key. In flight the
        # missing key and the absent walker must never identify the same actor.
        cook = (1.,0.,1.,0.,100,0,render.characterart.AJVAR_BASE,0,0.,0.,None,None,-1,None)
        walker = cook[:6] + (12,) + cook[7:] + (123,)
        renderer = NS()
        seen = []
        renderer._ped_pass = lambda people, hero: seen.append(renderer._live)
        with patch.object(render.actions, "PLAYER", [None]):
            render.Renderer._draw_ped_models(renderer, [cook])
            self.assertEqual(seen, [None])
            render.actions.PLAYER[0] = 123
            render.Renderer._draw_ped_models(renderer, [cook, walker], walker)
            self.assertEqual(seen[-1], (100,12))
            self.assertIsNone(renderer._live)
            renderer._ped_pass = Mock(side_effect=RuntimeError("test"))
            with self.assertRaises(RuntimeError):
                render.Renderer._draw_ped_models(renderer, [walker], walker)
            self.assertIsNone(renderer._live)

    def test_ground_noise(self):
        for x,z in [(-738,-136),(-18,10),(3270,1500)]:
            p = np.arange(256)*.5+.25
            xs,zs = x+p,z+p
            xx,zz = np.meshgrid(xs,zs)
            for i,size in enumerate((9,7.5,2.3,.9),1):
                np.testing.assert_array_equal(yardground.noise(xx,zz,size,i),
                                              yardground._grid_noise(xs,zs,size,i))

    def test_model_completion_order(self):
        from concurrent.futures import Future
        import modelpool
        futures = [Future() for _ in range(3)]
        with patch.object(modelpool, "_EX", NS(submit=Mock(side_effect=futures))):
            mb = modelpool.Builder()
            for key in range(3):
                self.assertTrue(mb.want(key,None))
            self.assertEqual(mb.ready(),[])
            futures[2].set_result(30)
            futures[0].set_result(10)
            self.assertEqual(mb.ready(),[(0,10),(2,30)])
            futures[1].set_exception(ValueError())
            self.assertEqual(mb.ready(),[])
            self.assertEqual(mb.failed,{1})
            self.assertFalse(mb.jobs)

    def test_ground_worker_does_not_block_prepared_geometry(self):
        import bake
        w = NS(chunk=128,margin=1,chunks={0:{"m":{}},1:{"m":{}}})
        with patch.object(bake.paving, "prepare_clear"):
            st = bake.Streamer(w,{})
        st._baking = (0,)
        with patch.object(bake.roadwear, "place"), patch.object(bake.runoff, "place"), \
                patch.object(st, "_bake", return_value=False) as draw_ground:
            st.update([0,1],True,50.)
        draw_ground.assert_called_once()
        self.assertEqual(st._baking, (0,))
        self.assertEqual(set(st.meshes), {0,1})

    def test_promotion_reuses_only_unchanged_live_meshes(self):
        import bake
        st = bake.Streamer.__new__(bake.Streamer)
        shell, facade = object(), object()
        st.world = NS(chunks={0:{"m":{1:(0,3),17:(1 << 44,9)}}})
        st._part,st._prep,st._tj,st.uploads = {},{},{},{}
        st.stale,st.lite_keys,st.meshes = set(),{0:(-2.,11.)},{0:[{1:shell,17:facade},0]}
        st.frame,st.recent,st.mesh_loaded,st.sph,st.shadow_revision = 0,[],1,{},0
        stream = st.building_stream = NS(levels=lambda *a:(1,),current={0:(2,)},preparing={})
        part = st._mesh_part(0,False,False)
        self.assertEqual(part[1],[(1,None),(17,(1 << 44,9))])
        st._drop_part(0)
        self.assertIs(st.meshes[0][0][17],facade)
        st.stale.add(0)
        self.assertEqual(st._mesh_part(0,False,False)[1][0],(1,(0,3)))
        st._drop_part(0)
        st.stale.clear()
        stream.current[0] = (1,)
        with patch.object(bake.gl3d,"free_model") as free:
            self.assertTrue(st._load_meshes(0))
            free.assert_not_called()
        self.assertNotIn(0,st.lite_keys)
        self.assertEqual(st.meshes[0][0],{1:shell,17:facade})

    def test_shadow_versions_include_replacements_and_removals(self):
        import bake
        st = bake.Streamer.__new__(bake.Streamer)
        st.world = NS(chunks={0:{"bb":(-5,-1,5,7)},1:{"bb":(300,0,320,20)}})
        st.recent,st.shadow_revision = [],0
        st.caster_changed(1)
        self.assertFalse(st.loaded_near(0,-10,-10,10,10))
        st.caster_changed(0)
        self.assertTrue(st.loaded_near(1,-10,-10,10,10))
        self.assertFalse(st.loaded_near(2,-10,-10,10,10))

    def test_runoff_publish_during_slot_scan(self):
        import runoff
        fields = {(1,0):object(),(50,0):object()}
        # Simulate another tile becoming ready while looking up an old slot.
        class Slots(dict):
            def get(self, slot):
                fields[0,0] = object()
                return super().get(slot)
        slots = Slots()
        with patch.object(runoff,"_fields",fields), patch.object(runoff,"_slots",slots), \
                patch.object(runoff,"_texture",1), patch.object(runoff,"rl"):
            runoff.place(NS(chunk=120),(0,0))
            self.assertEqual(list(slots),[(1,0)])
            self.assertNotIn((50,0),fields)
            runoff.place(NS(chunk=120),(0,0))
            self.assertIn((0,0),slots)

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
