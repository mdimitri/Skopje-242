"""Hidden real GL regression for game and viewer shader permutations."""
import os
from pathlib import Path
from types import SimpleNamespace
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tools/v2"))
import numpy as np
import pyray as rl
from cook import cook, TIERS
from renderer_v2.device import Device
from renderer_v2.resolve import Resolve
from renderer_v2.pages import visual_tier
import ultrabld
import gl3d
import buildinglod
import present
import selfie
import cockpit
import weather


def check_lod_band():
    """Both passes must partition the pixels, including at the feather and after reversal."""
    from renderer_v2.streaming import sweep, sweep_band
    fs = "#version 330\nout vec4 finalColor;\n" + gl3d._LOD_FS + """
    void main(){ lodClip(vec3(gl_FragCoord.x,0.,0.)); finalColor=vec4(1.); }
    """
    shader = rl.load_shader_from_memory(rl.ffi.NULL, fs)
    model = SimpleNamespace(materials=[SimpleNamespace(shader=shader)])
    target = rl.load_render_texture(128, 32)

    def mask(band, side):
        gl3d.lod_band(model, band, side)
        rl.begin_texture_mode(target)
        rl.clear_background(rl.BLACK)
        rl.begin_shader_mode(shader)
        rl.draw_rectangle(0, 0, 128, 32, rl.WHITE)
        rl.end_shader_mode()
        rl.end_texture_mode()
        img = rl.load_image_from_texture(target.texture)
        pixels = np.frombuffer(rl.ffi.buffer(img.data, 128*32*4), np.uint8).reshape(32,128,4)
        result = pixels[:,:,0] > 0
        rl.unload_image(img)
        return result

    try:
        box = ((0.,0.,0.), (128.,0.,0.))
        for closer in (True, False):
            params = sweep([box], (0.,0.,0.), closer, 32.)
            assert not mask(*sweep_band(params, 0.)).any()
            band, side = sweep_band(params, .5)
            incoming = mask(band, side)
            assert np.all(incoming != mask(band, -side))
            assert incoming[:,:48].all() == closer and incoming[:,80:].all() != closer
            assert .3 < incoming[:,63:65].mean() < .7
            assert mask(*sweep_band(params, 1.)).all()
        assert mask(None, 1.).all()
    finally:
        rl.unload_render_texture(target)
        rl.unload_shader(shader)


def check_history():
    """Red/blue hard cuts and resize must not leak the previous render target."""
    resolve = Resolve()
    try:
        for w, h in ((160, 90), (320, 180)):
            scene = present._hdr_target(w, h)
            depth = rl.rl_load_texture_depth(w, h, False)
            rl.rl_framebuffer_attach(scene.id, depth, rl.RL_ATTACHMENT_DEPTH, rl.RL_ATTACHMENT_TEXTURE2D, 0)
            try:
                for key, rgb in ((0, (200, 30, 20)), (0, (200, 30, 20)), (1, (20, 30, 200))):
                    rl.begin_texture_mode(scene)
                    rl.clear_background(rl.BLACK)
                    cam = rl.Camera3D(rl.Vector3(0, 0, 5), rl.Vector3(0, 0, 0), rl.Vector3(0, 1, 0), 55, 0)
                    rl.rl_set_clip_planes(0.5, 100)
                    rl.begin_mode_3d(cam)
                    vp = rl.matrix_multiply(rl.rl_get_matrix_modelview(), rl.rl_get_matrix_projection())
                    rl.draw_cube(rl.Vector3(0, 0, 0), 3, 3, 1, rl.Color(*rgb, 255))
                    rl.end_mode_3d()
                    rl.end_texture_mode()
                    state = (vp, (.5, 100), False, cam.position, rl.Vector3(0, 0, -1), key, 0., 0.)
                    result = resolve.run(scene, depth, state, present._hdr_target)
                    image = rl.load_image_from_texture(result.texture)
                    try:
                        pixel = rl.get_image_color(image, w//2, h//2)
                        np.testing.assert_allclose((pixel.r, pixel.g, pixel.b), rgb, atol=2)
                    finally:
                        rl.unload_image(image)
                # The cube front is 4.5 m away. A matching facade marker keeps
                # subpixel coverage, but a marker behind the cube must not.
                marker = present._hdr_target(w, h)
                try:
                    red = np.full((h,w,4), [200/255,30/255,20/255,1.], np.float16)
                    rl.update_texture(scene.texture,rl.ffi.cast("void *",red.ctypes.data))
                    for code, expected in ((-6.5,(54,30,194)),(-9.,(200,30,20))):
                        data = np.full((h,w,4), [0.,0.,code,1.], np.float16)
                        rl.update_texture(marker.texture,rl.ffi.cast("void *",data.ctypes.data))
                        result = resolve.run(scene,depth,state,present._hdr_target,motion=marker.texture)
                        image = rl.load_image_from_texture(result.texture)
                        try:
                            pixel = rl.get_image_color(image,w//2,h//2)
                            np.testing.assert_allclose((pixel.r,pixel.g,pixel.b),expected,atol=3)
                        finally:
                            rl.unload_image(image)
                finally:
                    rl.unload_render_texture(marker)
                transmission = []
                for rain in (0.,1.):
                    resolve.run(scene,depth,state[:-1]+(rain,),present._hdr_target)
                    image = rl.load_image_from_texture(resolve.field.texture)
                    try:
                        data = np.frombuffer(rl.ffi.buffer(image.data,image.width*image.height*8),np.float16)
                        field = data.reshape(image.height,image.width,4)
                        volume = field[-image.height//3:,:image.width//2]
                        assert np.isfinite(volume).all()
                        transmission.append(float(volume[:,:,3].mean()))
                    finally:
                        rl.unload_image(image)
                for mode in range(1,8):
                    resolve.debug = mode
                    image = rl.load_image_from_texture(resolve.run(scene,depth,state,present._hdr_target).texture)
                    try:
                        data = np.frombuffer(rl.ffi.buffer(image.data,image.width*image.height*8),np.float16)
                        assert np.isfinite(data).all(),mode
                    finally:
                        rl.unload_image(image)
                resolve.debug = 0
                print("clear and wet transmission",transmission)
                assert 0<transmission[1]<transmission[0]<=1.
            finally:
                rl.rl_unload_texture(depth)
                rl.unload_render_texture(scene)
    finally:
        resolve.close()


def check_bounds():
    from tempfile import TemporaryDirectory
    from renderer_v2.pages import covered_faces, corner_file, closest_budget
    tips = np.array([[0.,0.,0.], [10.,0.,0.]])
    faces = np.array([[[0.,0.,0.], [10.,0.,0.], [0.,.01,0.]],
                      [[0.,0.,0.], [.05,0.,0.], [0.,.01,0.]]])
    np.testing.assert_array_equal(covered_faces(tips, faces, .12), [False, True])
    with TemporaryDirectory() as directory:
        root = Path(directory)
        for level, count in (("high", 12), ("medium", 6), ("low", 9)):
            file = corner_file(root, "thin", level)
            file.parent.mkdir(parents=True, exist_ok=True)
            np.save(file, np.arange(count, dtype=np.uint32))
        assert closest_budget(root, "thin", "low") == corner_file(root, "thin", "medium")
        assert closest_budget(root, "thin", "high") == corner_file(root, "thin", "high")


def main():
    check_bounds()
    rl.set_config_flags(rl.FLAG_WINDOW_HIDDEN)
    rl.init_window(320, 180, "V2 shader tests")
    try:
        import grass
        for name, vs, fs in (
                ("grass", grass.GRASS_VS, grass.GRASS_FS),
                ("building", gl3d.DETAIL_VS, gl3d.BUILD_FS),
                ("road", gl3d.DETAIL_VS, gl3d.SOLID_FS),
                ("terrain", gl3d.DETAIL_VS, gl3d.DETAIL_FS),
                ("tree", gl3d.TREE_VS, gl3d.TREE_FS),
                ("car", gl3d.CAR_VS, gl3d._car_fs()),
                ("object", gl3d.OBJECT_VS, gl3d._object_fs()),
                ("far", buildinglod.VS, buildinglod.FS),
                ("sky", rl.ffi.NULL, selfie.SKY_FS),
                ("flare", rl.ffi.NULL, cockpit.FLARE_FS),
                ("rain", weather._RAIN_VS, weather._RAIN_FS),
                ("grade", present.Present._VS, present.FS),
                ("focus", present.Present._VS, present.DOF_FS),
                ("composite", present.Present._VS, present.DOF_COMP_FS)):
            sh = rl.load_shader_from_memory(vs, fs)
            assert sh.id not in (0, rl.rl_get_shader_id_default()), name
            if name in ("building", "tree", "car", "object"):
                assert rl.get_shader_location(sh, "lodBand[0]") >= 0, name
            rl.unload_shader(sh)
        check_lod_band()
        check_history()
        Device().close()
        path = next((ROOT / "assets/buildings").glob("osm_1001530936*/*.glb"), None)
        if path is not None:
            pages = dict(cook(path, TIERS))
            source = pages["ultra"]
            original = tuple(a[source.indices.ravel()] for a in (source.position, source.uv, source.color))
            entry = ("bin", ultrabld._key(path) + ".bin", 0, len(original[0]), (0, 0, 0))
            virtual = SimpleNamespace(entries={1: (None, [], [entry])})
            for name, page in pages.items():
                assert len(page.indices) <= len(source.indices)
                np.testing.assert_array_equal(np.unique(page.feature), np.unique(source.feature))
                drawn = visual_tier(virtual, 1, original, name)
                for actual, expected in zip(drawn, (page.position, page.uv, page.color)):
                    np.testing.assert_array_equal(actual, expected[page.indices.ravel()])
                for op in (np.min, np.max):
                    np.testing.assert_array_equal(op(page.position, axis=0), op(source.position, axis=0))
                print(name, len(page.indices))
            virtual.entries[2] = ((0, 3), [], [entry, entry])
            both = tuple(np.concatenate((a[:3], a, a)) for a in original)
            mixed = visual_tier(virtual, 2, both, ("low", "ultra"))
            low = visual_tier(virtual, 1, original, "low")
            for actual, reduced, full in zip(mixed, low, original):
                np.testing.assert_array_equal(actual, np.concatenate((full[:3], reduced, full)))
            from renderer_v2.streaming import BuildingStream, select
            bounds = [((0, 0, 0), (100, 25, 100)), ((400, 0, 0), (410, 10, 10))]
            assert select(bounds, (145, 0, 0), ()) == (0, 3)
            assert select(bounds, (150, 0, 0), ()) == (1, 3)
            assert select(bounds, (145, 0, 0), (1, 3)) == (1, 3)
            assert select(bounds, (137, 0, 0), (1, 3)) == (0, 3)
            assert select(bounds, (50, 210, 50), ()) == (3, 3)
            off = 1 << 44
            virtual.entries[off] = virtual.entries[2]
            records = [(lo, hi, [(17, 3+i*entry[3], entry[3])]) for i, (lo, hi) in enumerate(bounds)]
            world = SimpleNamespace(_ultra=virtual, chunks={1: {"lod": records[::-1]}})
            stream = BuildingStream()
            stream.eye = (50, 0, 0)
            request = stream.prepare(SimpleNamespace(world=world), 1, off)
            assert request == ["ultra", "low"]
            from unittest.mock import patch
            virtual.sources = {entry[1]:path}
            with patch("renderer_v2.pages.corner_file",return_value=ROOT/"tmp/missing_visual_corner.npy"):
                full = visual_tier(virtual,off,both,request,allow_cook=False)
            stream.published(1)
            assert stream.current[1] == (0,0)
            assert full is both  # no gather or copy when every building stays at full detail
            for actual, expected in zip(full,both):
                np.testing.assert_array_equal(actual,expected)
            camera = rl.Camera3D(rl.Vector3(160,0,0),rl.Vector3(),rl.Vector3(0,1,0),30.,0)
            stream.camera(camera,2160)
            assert stream.levels(SimpleNamespace(world=world),1,off)[0] == 0
            camera.fovy = 90.
            stream.camera(camera,1080)
            assert stream.levels(SimpleNamespace(world=world),1,off)[0] == 1
            stream.worker.shutdown()
        else:
            print("SKIP optional local Ultra fixture")
        print("PASS renderer V2")
    finally:
        rl.close_window()


if __name__ == "__main__":
    main()
