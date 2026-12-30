"""Compare ordered native packets against direct raylib draws, including material and transform changes."""
import numpy as np
from test_geometry import gl3d, geometry, rl, pixels, sphere
from renderer_v2.native import P


def check():
    scene = geometry.Scene()
    target = rl.load_render_texture(512, 512)
    v = rl.Vector3
    eye = v(0,0,6)
    cam = rl.Camera3D(eye,v(),v(0,1,0),60.,0)
    models = []
    for i in range(6):
        pos, uv, col, normals = sphere(14)
        pos = pos*.52 + np.array([(i-2.5)*1.1,0.,0.],np.float32)
        col[:,:3] = (30*i+40,180,180-20*i)
        m = gl3d.make_model(pos, uv, col, normals if i%2 else None)
        if i != 3:
            gl3d.object_detail(m, "character" if i%2 else "vehicle", i*5)
        m.materials[0].maps[0].color = rl.Color(255,255-20*i,255,255)
        models.append(m)
    commands = (P*(3*len(models)))()
    for i, model in enumerate(models):
        commands[i*3] = geometry.pointer(model.meshes[0])
        commands[i*3+1] = geometry.pointer(model.materials[0])
    from frame_native import driver
    modes = ["source", "packets"]
    if driver:
        driver.bind_geometry(scene)
        modes.append("driver")
    try:
        for wet, hour in ((0.,13.),(.8,23.)):
            gl3d.weather_frame(eye,wet,0.,float(hour>18),0.,hour=hour)
            transform = rl.matrix_rotate_z(.22)
            for mode in modes:
                rl.begin_texture_mode(target)
                rl.clear_background(rl.MAGENTA)
                rl.begin_mode_3d(cam)
                rl.rl_disable_backface_culling()
                rl.rl_push_matrix()
                rl.rl_translatef(.1,-.15,0.)
                if mode == "source":
                    for m in models:
                        rl.draw_mesh(m.meshes[0],m.materials[0],transform)
                elif mode == "packets":
                    assert scene.packets(scene.api,scene.pipeline,commands,len(models),geometry.pointer(transform)) == 0
                else:
                    # A split in the middle of a material range must not drop
                    # the last mesh or leave the active texture unit changed.
                    driver.meshes([models[0]]*128+models,transform)
                rl.rl_pop_matrix()
                rl.end_mode_3d()
                rl.end_texture_mode()
                frame = pixels(target)
                if mode == "source":
                    assert np.count_nonzero(np.any(frame[:,:,:3]!=[255,0,255],axis=2)) > 10000
                    ref = frame
                else:
                    diff = np.abs(frame.astype(int)-ref)
                    print(mode, hour, "max error", diff.max(), "changed", np.any(diff,axis=2).sum())
                    np.testing.assert_array_equal(frame,ref)
        if driver:
            before = scene.commands
            driver.meshes([],rl.matrix_identity())
            assert scene.commands == before == (128+len(models))*2 and scene.batches == 4
    finally:
        if driver:
            driver.bind_geometry(None)
        scene.close()
        for m in models:
            gl3d.free_model(m)
        rl.unload_render_texture(target)


if __name__=="__main__":
    rl.set_trace_log_level(rl.LOG_WARNING)
    rl.set_config_flags(rl.FLAG_WINDOW_HIDDEN)
    rl.init_window(512,512,"native commands")
    try:
        check()
    finally:
        rl.close_window()
