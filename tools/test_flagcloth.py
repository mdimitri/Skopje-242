"""The national flag: its drawing, where it flies, and the stiff flags of older worlds."""
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import flagcloth
import wind


RENDER = "--render" in sys.argv
if RENDER:
    sys.argv.remove("--render")


class FlagTest(unittest.TestCase):
    def test_drawing(self):
        px = flagcloth.pixels(140)[:, :, :3].astype(int)                  # one pixel per unit of the official drawing
        self.assertEqual(px.shape, (140, 280, 3))
        self.assertGreater(min((px == px[::-1]).mean(), (px == px[:, ::-1]).mean()), .95)
        for (u, v), col in (((0, 0), flagcloth.GOLD), ((0, 22), flagcloth.RED), ((0, 60), flagcloth.GOLD), ((130, 0), flagcloth.GOLD),
                            ((22, 0), flagcloth.RED), ((120, 65), flagcloth.GOLD), ((70, 20), flagcloth.RED), ((40, 50), flagcloth.RED)):
            self.assertEqual(tuple(px[70 - v if v else 69, 140 + u if u < 140 else 139]), col, (u, v))

    def test_where_flags_fly(self):
        world = SimpleNamespace(flags=[(1., 2., 9., 1.6)], sites=[("school", 10., 20., 12.), ("pitch", 50., 50., 9.)], th=lambda x, z: 3.)
        yard = SimpleNamespace(gates=[(0., 0., 0., 6., 0., -1.)])
        flags = flagcloth.collect(world, [yard])
        self.assertEqual(flags.shape, (3, 4))
        np.testing.assert_allclose(flags[1], (10., 20., 9.9, 1.))
        np.testing.assert_allclose(flags[2], (7., 2.5, 10.4, 1.2))

    def test_baked_school_flag_goes(self):
        world = SimpleNamespace(sites=[("school", 10., 20., 12.)], th=lambda x, z: 3.)
        pos = np.array([(10.6, 9.4, 20.)] * 3 + [(10., 6., 20.)] * 3 + [(40., 9.4, 20.)] * 3, np.float32)
        col = np.array([(210, 30, 30, 255)] * 3 + [(120, 120, 120, 255)] * 3 + [(210, 30, 30, 255)] * 3, np.uint8)
        out = flagcloth.without_school_cloth(world, pos, col)
        self.assertTrue((out[:3] == 0).all())
        np.testing.assert_array_equal(out[3:], pos[3:])

    @unittest.skipUnless(RENDER, "use --render for native cloth playback")
    def test_native_playback(self):
        import fastrl
        from test_building_lod import pixels, rl
        import gl3d
        rl.set_trace_log_level(rl.LOG_WARNING)
        rl.set_config_flags(rl.FLAG_WINDOW_HIDDEN)
        rl.init_window(512,512,"flag playback")
        try:
            rt = rl.load_render_texture(512,512)
            v = rl.Vector3
            eye = (0.,0.,6.)
            camera = rl.Camera3D(v(*eye),v(),v(0,1,0),60.,0)
            flags = np.array([[-2.,0.,1.5,1.3],[.25,0.,1.,2.4],[.5,0.,0.,1.],[800.,0.,1.,1.]])
            cloth = flagcloth.Cloth(flags)
            native = cloth.native
            if native is None:
                self.skipTest("native draw unavailable")
            for hour in (13.,23.):
                gl3d.weather_frame(camera.position,.6,0.,float(hour>18),0.,hour=hour)
                for t in (0., .013, 8.717, 99.999, 100., 3600.33):
                    for mode in (None,native):
                        cloth.native = mode
                        visited = []
                        def seen(x,z,y,pad):
                            visited.append(x)
                            return x<.5
                        rl.begin_texture_mode(rt)
                        rl.clear_background(rl.MAGENTA)
                        rl.begin_mode_3d(camera)
                        cloth.draw(t,eye,seen)
                        rl.end_mode_3d()
                        rl.end_texture_mode()
                        self.assertEqual(visited,[-2.,.25,.5])
                        frame = pixels(rt)
                        if mode is None:
                            self.assertGreater(np.count_nonzero(np.any(frame[:,:,:3]!=[255,0,255],axis=2)),500)
                            ref = frame
                        else:
                            np.testing.assert_array_equal(frame,ref)
            rl.unload_render_texture(rt)
        finally:
            rl.close_window()

    def test_motion(self):
        m = flagcloth.Motion()
        for k, h in enumerate(m.hoists):
            take = m.takes[k].reshape(-1, 11, 21, 3)
            self.assertLess(np.linalg.norm(np.diff(take, axis=2), axis=-1).sum(-1).max(), 2.15)          # the cloth does not stretch
            np.testing.assert_allclose(take[:, :, 0], np.broadcast_to(take[0, :, 0], take[:, :, 0].shape))   # held at the pole
            fly = take[:, :, -1, 1].mean(1)
            self.assertLess(fly.min(), -1.8)                                                             # hangs in a lull
            self.assertGreater(fly.max(), -.75)                                                          # flies in a gust
            speed = np.linalg.norm(np.diff(take[:, 5, -1], axis=0, append=take[:1, 5, -1]), axis=1) * m.fps * h
            self.assertLess(speed.max(), 14)
            self.assertLess(speed[-1], 1)                                                                # no jump where the loop closes

    def test_same_wind(self):
        """Flags of one square lift and fall together, but not in step; hours of play change nothing."""
        m = flagcloth.Motion()
        t = np.arange(0, 100, .5)
        a, b = (np.array([m.at(s, x, z, 1.3)[0][:, 1].mean() for s in t]) for x, z in ((0., 0.), (12., 7.)))
        self.assertGreater(np.corrcoef(a, b)[0, 1], .8)
        self.assertGreater(np.abs(a - b).max(), .02)
        np.testing.assert_allclose(m.at(3., 5., 5., 1.3)[0], m.at(3. + 3600 * 5, 5., 5., 1.3)[0], atol=1e-3)

    def test_trees_feel_the_wind_of_the_flags(self):
        m, gale = flagcloth.Motion(), wind.table()
        self.assertEqual(gale.shape, (wind.LOOP + 2, 4))
        np.testing.assert_array_equal(gale[-2:], gale[:2])                                               # the loop closes
        push = np.hypot(gale[:-2, 0], gale[:-2, 1])
        self.assertLess(push.min(), .02)
        self.assertGreater(push.max(), .8)
        lift = np.array([m.at(s, 0., 0., 1.3)[0].reshape(11, 21, 3)[:, -1, 1].mean() for s in range(wind.LOOP)])
        self.assertGreater(np.corrcoef(push, lift)[0, 1], .7)                                            # flags fly when the trees lean


if __name__ == "__main__":
    unittest.main()
