"""Read back instanced vehicle paint and the normal draw immediately after it."""
import os
import sys
from pathlib import Path

os.environ["SK242_RENDERER"] = "V2"
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import numpy as np
import pyray as rl
import gl3d
from renderer_v2.motion import Motion
from renderer_v2.traffic_batch import TrafficBatch, paint


def check():
    pos = np.array([[-.4, -.4, 0], [.4, -.4, 0], [0, .4, 0]], np.float32)
    driver = pos * .25 + [0, .46, 0]
    model = gl3d.make_model(np.vstack((pos, driver)), np.array([[1, 0]]*3 + [[-1, 0]]*3),
                            np.array([[190, 40, 40, 255]]*3 + [[255]*4]*3))
    gl3d.gloss_apply(model, textured=True)
    target = rl.load_render_texture(128, 128)
    camera = rl.Camera3D(rl.Vector3(0,0,2), rl.Vector3(), rl.Vector3(0,1,0), 2., rl.CAMERA_ORTHOGRAPHIC)
    motion = Motion(vectors=False)
    motion.begin(rl.matrix_identity())
    batch = TrafficBatch(motion)
    assert paint(0, 40) is None
    for i in range(15):
        batch.add(model, rl.matrix_translate(-3, 0, 0), ("car", i+2), paint(0, i))
    for i, x in enumerate((-.5, .5)):
        batch.add(model, rl.matrix_translate(x, .4, 0), ("car", i), paint(0, i, empty=i==1))
    rl.begin_texture_mode(target)
    rl.clear_background(rl.BLACK)
    rl.begin_mode_3d(camera)
    batch.flush()
    # Missing near model and indicator fallback keep the same blue as the
    # distant instance. Restoring the uniform must leave the next car red.
    assert paint(0, 40, pending=True)
    pending = gl3d.pending_paint(model, 0, 1)
    assert pending is not None
    rl.draw_mesh(model.meshes[0], model.materials[0], rl.matrix_translate(-.5, -.5, 0))
    gl3d.clear_pending_paint(pending)
    rl.draw_mesh(model.meshes[0], model.materials[0], rl.matrix_translate(.5, -.5, 0))
    rl.end_mode_3d()
    rl.end_texture_mode()
    image = rl.load_image_from_texture(target.texture)
    red, blue, single = [rl.get_image_color(image, x, y) for x, y in ((32,88), (96,88), (96,30))]
    print([(p.r,p.g,p.b) for p in (red,blue,single)])
    fallback = rl.get_image_color(image, 32, 30)
    assert fallback.b > 2*fallback.r and abs(fallback.b-blue.b) <= 8
    assert red.r > 2*red.b and blue.b > 2*blue.r and single.r > 2*single.b
    assert rl.get_image_color(image, 32, 118).r > 100
    assert rl.get_image_color(image, 96, 118).r == 0
    assert motion.parts["car", 1][-1].m15 == 1
    rl.unload_image(image)
    rl.unload_render_texture(target)
    gl3d.free_model(model)


if __name__ == "__main__":
    rl.set_config_flags(rl.FLAG_WINDOW_HIDDEN)
    rl.init_window(128, 128, "Traffic instances")
    try:
        check()
    finally:
        rl.close_window()
