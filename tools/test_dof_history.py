"""GPU regression: the depth of field must show only the current frame (its half-size buffer once kept old frames as a ghost
picture on everything just beyond the focus distance).

Run with the managed Python. Opens a hidden window, not the game.
"""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import pyray as rl
import present


def frame(p, cam, color, lens=None):
    rl.begin_drawing()
    p.begin(True)
    rl.clear_background(color)
    rl.rl_set_clip_planes(0.3, 1000.0)
    rl.begin_mode_3d(cam)
    rl.draw_plane(rl.Vector3(0, 0, 0), rl.Vector2(1500, 1500), color)
    rl.end_mode_3d()
    p.set_dof(1.0, 8.5, 0.3, 1000.0, 0.4, 2.8, fovy=lens)
    p.end(False, False)
    rl.rl_draw_render_batch_active()
    return read_frame()


def read_frame():
    img = rl.load_image_from_screen()
    a = np.frombuffer(rl.ffi.buffer(img.data, img.width * img.height * 4), np.uint8).reshape(img.height, img.width, 4)[:, :, :3].astype(int)
    rl.unload_image(img)
    rl.end_drawing()
    return a


def columns(p, fovy):
    # Subtend about four internal pixels per column at 400 metres.
    cam = rl.Camera3D(rl.Vector3(), rl.Vector3(0,0,-1), rl.Vector3(0,1,0), 60., rl.CAMERA_PERSPECTIVE)
    rl.begin_drawing()
    p.begin(True)
    rl.clear_background(rl.BLACK)
    rl.rl_set_clip_planes(.3, 1000.)
    rl.begin_mode_3d(cam)
    for i in range(-48,49):
        rl.draw_cube(rl.Vector3(i*3.5,0,-400), 1.75, 120., 1., rl.WHITE)
    rl.end_mode_3d()
    p.set_dof(1.,18.,.3,1000.,.4,2.8,fovy=fovy)
    p.end(False,False)
    rl.rl_draw_render_batch_active()
    return read_frame()[240:300,340:620].std()


def main():
    rl.set_trace_log_level(rl.LOG_WARNING)
    rl.set_config_flags(rl.FLAG_WINDOW_HIDDEN)
    rl.init_window(960, 540, "Depth of field regression")
    p = present.Present()
    p.activate(1920, 1080)
    cam = rl.Camera3D(rl.Vector3(0, 4, 0), rl.Vector3(0, 1, 8), rl.Vector3(0, 1, 0), 55.0, rl.CAMERA_PERSPECTIVE)
    blue, grey = rl.Color(20, 40, 200, 255), rl.Color(120, 120, 120, 255)
    for _ in range(200):
        still = frame(p, cam, grey)
    for _ in range(30):
        frame(p, cam, blue)
    ghost = np.abs(frame(p, cam, grey) - still).max(axis=(1, 2))     # the same picture again: nothing of the blue may be left
    rows = np.flatnonzero(ghost > 2)
    print(f"after 30 blue frames: {ghost.max()} levels off" + (f", rows {rows[0]}-{rows[-1]} of {len(ghost)}" if len(rows) else ""))
    # Far blur must depend on the lens, not the map's clip distance.
    p.set_dof(1., 18., .3, 1000., fovy=60.)
    wide = p._dof_curve[3]
    assert 0 < wide < .5
    p.set_dof(1., 18., .3, 4000., fovy=60.)
    assert p._dof_curve[3] == wide
    p.set_dof(1., 18., .3, 4000., fovy=30.)
    assert p._dof_curve[3] > 4 * wide
    p.set_dof(2., 18., .3, 4000., fovy=60.)
    assert p._dof_curve[3] == 2 * wide
    original, limited = columns(p,None), columns(p,60.)
    print("400 m column contrast", original, limited)
    assert limited > original * 1.5
    for w,h in ((1920,1080),(960,540)):
        p.activate(w,h)
        expected = frame(p,cam,grey,cam.fovy)
        frame(p,cam,blue,cam.fovy)
        assert np.max(np.abs(frame(p,cam,grey,cam.fovy) - expected)) <= 2
    rl.close_window()
    if len(rows):
        sys.exit("FAIL: old frames show through")
    print("dof history OK")


if __name__ == "__main__":
    main()
