"""Visual street pages must retain baked profiles and exclude other owners."""
from pathlib import Path
import sys
import unittest
from types import SimpleNamespace
import zlib
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
from renderer_v2 import streets


class SurfaceTests(unittest.TestCase):
    def test_source_heights(self):
        palette = [(56,60,65),(236,233,216),(178,172,158),(200,194,178),
                   (109,135,80),(109,135,80),(56,60,65)]
        heights = [.06,.071,.205,.35,.35,.193,10.]
        p = np.array([(i+x,h,z) for i,h in enumerate(heights)
                      for x,z in [(0,0),(.9,0),(0,1)]],np.float32)
        col = np.repeat(np.array([(*c,255) for c in palette],np.uint8),3,axis=0)
        key = (0,0)
        ch = {"m":{3:(0,len(p))},"lod":[(None,None,[(3,18,3)])]}
        w = SimpleNamespace(chunks={key:ch},mesh_arrays=lambda *_:(p,None,col),
                            th_v=lambda x,z:np.zeros_like(x))
        vertices,_,paint = streets.surfaces(w,key)
        self.assertEqual(len(vertices),18)
        # Asphalt comes first. The marking at source height is drawn last.
        np.testing.assert_allclose(vertices[::3,1],[.06,.205,.35,.35,.193,.071])
        np.testing.assert_equal(paint[::3,:3],np.array(
            [palette[0],palette[2],(94,146,72),(94,146,72),palette[5],palette[1]]))

    def test_material_handover(self):
        # Overhead, one pixel spans just over one metre. Loading the detailed
        # owner should not change the shading of a single road or lawn.
        import gl3d
        from test_building_lod import pixels,rl
        rl.set_trace_log_level(rl.LOG_WARNING)
        rl.set_config_flags(rl.FLAG_WINDOW_HIDDEN)
        rl.init_window(128,128,"Street handover")
        rt = rl.load_render_texture(128,128)
        eye = rl.Vector3(0,420,0)
        cam = rl.Camera3D(eye,rl.Vector3(),rl.Vector3(0,0,-1),20.,0)
        colours = [(57,61,66),(236,233,216),(94,146,72),(109,135,80)]
        pos = np.array([((i+x-2)*40,0,z*80) for i in range(4)
                        for x,z in [(0,-1),(0,1),(1,1),(1,1),(1,-1),(0,-1)]],np.float32)
        col = np.repeat(np.array([(*c,255) for c in colours],np.uint8),6,axis=0)
        model = gl3d.make_model(pos,np.zeros((24,2),np.float32),col)
        shaders = [rl.load_shader_from_memory(vs,fs) for vs,fs in
                   [(gl3d.DETAIL_VS,gl3d.SOLID_FS),(streets.VS,streets.FS)]]
        for shader in shaders:
            self.assertNotIn(shader.id,(0,rl.rl_get_shader_id_default()))
            gl3d._sun_register(shader)
        for wet,dark in ((0.,0.),(.85,1.)):
            gl3d.weather_frame(eye,wet,wet,dark,0.,hour=22 if dark else 13)
            images = []
            for shader in shaders:
                model.materials[0].shader = shader
                rl.begin_texture_mode(rt)
                rl.clear_background(rl.BLACK)
                rl.begin_mode_3d(cam)
                rl.rl_disable_backface_culling()
                rl.draw_mesh(model.meshes[0],model.materials[0],rl.matrix_identity())
                rl.end_mode_3d()
                rl.end_texture_mode()
                images.append(pixels(rt)[:,:,:3].astype(int))
            self.assertGreater(np.ptp(images[0]),2)
            if not dark:
                self.assertGreater(images[0][64,48].mean(),images[0][64,16].mean()+10.)
            np.testing.assert_allclose(*images,atol=1)
        gl3d.free_model(model)
        for shader in shaders:
            rl.unload_shader(shader)
        rl.unload_render_texture(rt)
        rl.close_window()

    def test_coverage(self):
        road = np.full((600,600),6,np.uint8)
        road[:,40:45] = 35
        road[40:44] = 20
        world = SimpleNamespace(hx=300,hy=300,areas=[],wlines=[],buildings=[],
                                road_surface_tiles={(0,0):zlib.compress(road)})
        colour = streets.land_colour(world)
        np.testing.assert_equal(colour[150,150],(86,86,84))
        np.testing.assert_equal(colour[150,160],(76,106,45))
        np.testing.assert_equal(colour[150,161],(84,91,74))
        np.testing.assert_equal(colour[160,160],(151,147,135))


if __name__=="__main__":
    unittest.main()
