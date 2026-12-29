"""Particle motion and optional hidden-window driver checks. Run with --render for GL."""
from pathlib import Path
import sys
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import actors
import fx
import runoff
import vehicles


def test_emissions():
    p = fx.Particles()
    car = actors.Body(0, 0, 0, vehicles.ENGINE_SOUND.index("engine_diesel"))
    p.tailpipe(car, 1)
    assert not p.p
    car.empty = False
    car.drive_pedal = 1.
    p.tailpipe(car, 1)
    assert p.p and all(q[13] == "e" and q[0] < 0 and q[3] < 0 for q in p.p)
    speed = abs(p.p[0][3])
    p.update(.25)
    assert abs(p.p[0][3]) < .4 * speed
    p.p.clear()
    car.kind = vehicles.ENGINE_SOUND.index("engine_ev")
    p.tailpipe(car, 1)
    assert not p.p
    car.set_health(0)
    car.burn = 2.
    p.burning(car, .5)
    assert {"s", "f"} <= {q[13] for q in p.p}
    car.out = True
    p.p.clear()
    p.burning(car, 1)
    assert all(q[13] == "s" for q in p.p)


def test_water():
    p = fx.Particles()
    car = actors.Body(0, 0, 0)
    car.vx = -17.
    with patch("weather.puddle_at", return_value=1.), patch.object(fx, "GROUND", lambda x, z: 8.):
        runoff.splashes = drops = runoff.Splashes()
        for _ in range(9):
            p.wheel_spray(car, .1, 1., 0., True)
        flying = drops.at[:, 3] < 1
        assert flying.any() and (drops.at[flying, 1] == 8.).all() and (drops.push[flying, 0] < 0).all()
        assert (drops.push[flying, 3] * drops.at[flying, 2] > 0).all()                 # to the outside of the car
        p.rain_hit(0, 0, .8)
        assert any(q[13] == "r" and 8. < q[1] < 8.04 for q in p.p)
    for _ in range(60):
        p.update(1/60)
        assert all(q[1] >= 8.05 for q in p.p if q[13] == "j")
    assert not p.p
    p.splash(0, 0, wet=0)
    assert not p.p
    p.splash(0, 0, speed=19, in_puddle=False)
    assert [q[13] for q in p.p] == ["p"]


def test_blast():
    p = fx.Particles(max_particles=250)
    p.explosion(0, 0)
    eye = SimpleNamespace(x=0, z=0)
    assert {"flash", "p", "x", "s", "k", "d"} == {q[13] for q in p.p}
    assert p.fire_lights([], eye, 0)[0][3] > 10
    for _ in range(13):
        p.update(1/60)
    assert p.fire_lights([], eye, .22)[0][3] < 1
    assert all(2. < q[8] < 3.2 for q in p.p if q[13] == "x")
    for _ in range(107):
        p.update(1/60)
    assert p.p and all(q[13] == "s" for q in p.p)
    assert not p.fire_lights([], eye, 2)
    for _ in range(5):
        p.explosion(0, 0)
    assert len(p.p) == p.max
    p.update(5.)
    assert not p.p


def test_hose():
    p = fx.Particles()
    b = actors.Body(6.5, 0, 0)
    b.set_health(-1)
    b.exploded = True
    b.az = 12.
    c = SimpleNamespace(pose="spray", h=0.)
    job = SimpleNamespace(kind="fire", state="work", target=b, crew=[c])
    p.hoses([job], {id(c): (.46, b.az + 1.18, 0.)}, .5, .3, 0.)
    start, hit, _ = p.jets[0]
    assert abs(start[0] - .70) < 1e-6 and abs(start[1] - b.az - 1.155) < 1e-6
    assert abs(hit[0] - b.x) < 1. and hit[1] > b.az + 1.
    assert {"j", "p", "s"} == {q[13] for q in p.p}
    assert all(abs(q[0] - hit[0]) < .3 for q in p.p)
    p.explosion(b.x, b.y, base=b.az)
    p.burning(b, .1)
    assert all(q[1] > b.az and q[14] == b.az + .05 for q in p.p)
    lights = p.fire_lights([b], SimpleNamespace(x=0, z=0), 0.)
    assert len(lights) == 2 and all(light[1] > b.az for light in lights)
    p.jets.clear()
    c.pose = None
    p.hoses([job], {}, 1., .3, 0.)
    assert not p.jets
    p.water_entry(0, 0, 0., True)
    assert any(q[13] == "r" for q in p.p)


def test_spray_budget():
    p = fx.Particles(max_particles=250)
    car = actors.Body(0, 0, 0)
    car.vx = 24.
    wreck = actors.Body(4, 0, 0)
    wreck.set_health(0.)
    wreck.burn = 2.
    with patch("weather.puddle_at", return_value=1.):
        for frame in range(121):
            if frame % 2 == 0:
                p.burning(wreck, 1/30)
            if frame == 90:
                p.explosion(4, 0)
            p.update(1/60)
            p.wheel_spray(car, 1/60, 1., 0., True)
    assert sum(q[13] == "x" for q in p.p) == 18
    assert (runoff.splashes.at[:, 3] < 9.).any()


def check_heat():
    import gl3d
    import numpy as np
    import present
    import pyray as rl
    from renderer_v2.resolve import Resolve

    resolve = Resolve()
    scene = present._hdr_target(480, 320)
    depth = present.Present._depth_tex(SimpleNamespace(rt=scene, depth=0))
    rl.set_texture_filter(scene.texture, rl.TEXTURE_FILTER_BILINEAR)
    cam = rl.Camera3D((0,0,6), (0,0,0), (0,1,0), 45, 0)
    rl.rl_set_clip_planes(.1, 100.)
    rl.begin_texture_mode(scene)
    rl.clear_background(rl.BLACK)
    rl.begin_mode_3d(cam)
    vp = rl.matrix_multiply(rl.rl_get_matrix_modelview(), rl.rl_get_matrix_projection())
    # Identical stripes in front of the fire on the left and behind it on the right.
    rl.draw_cube((-2,0,2.95), 4., 10., .01, rl.BLACK)
    for z, side in ((3., -1), (-3., 1)):
        for i in range(32):
            step = (6.-z)*.02
            rl.draw_cube(((i+.5)*side*step,0,z), step*.5, 10., .01, rl.WHITE)
    rl.end_mode_3d()
    rl.end_texture_mode()
    camera = (vp, (.1,100.), False, cam.position, rl.Vector3(0,0,-1), None, 0., 0.)
    frames = []
    for t in (0., .3, .6, 0.):
        fires = ((0.,-.85,0.,1.),) if t else ()
        gl3d.weather_frame(cam.position, 0., 0., 0., t, fires=fires)
        resolve.last = None
        out = resolve.run(scene, depth, camera, lambda w,h: present._color_target(w,h,True))
        rl.begin_drawing()
        rl.draw_texture(out.texture, 0, 0, rl.WHITE)
        rl.rl_draw_render_batch_active()
        img = rl.load_image_from_screen()
        frames.append(np.frombuffer(rl.ffi.buffer(img.data, 480*320*4), np.uint8).reshape(320,480,4)[:,:,0].copy())
        rl.unload_image(img)
        rl.end_drawing()
    assert np.array_equal(frames[0], frames[-1])
    for a,b in zip(frames, frames[1:]):
        delta = np.abs(a.astype(int)-b)
        assert delta[:,:239].max() <= 1 and delta[:,340:].max() <= 1
        assert np.count_nonzero(delta[:,241:] > 10) > 200
    resolve.close()
    rl.unload_render_texture(scene)
    rl.rl_unload_texture(depth)


def render():
    import gl3d
    import numpy as np
    import pyray as rl
    rl.set_config_flags(rl.FLAG_WINDOW_HIDDEN)
    rl.init_window(480, 320, "Particles")
    fx.warm_particles()
    assert fx._SHADER.id not in (0, rl.rl_get_shader_id_default())
    for eye, up in [((0, 1, 5), (0, 1, 0)), ((0, 7, 0), (0, 0, -1))]:
        cam = rl.Camera3D(eye, (0, 1, 0), up, 45, 0)
        p = fx.Particles()
        p.fire(0, 0, 12)
        p.update(.1)
        rl.begin_drawing()
        rl.clear_background(rl.BLACK)
        p.draw(cam, .8)
        img = rl.load_image_from_screen()
        pixels = np.frombuffer(rl.ffi.buffer(img.data, img.width * img.height * 4), np.uint8).reshape(img.height, img.width, 4)
        hot = pixels[:, :, 0] > 160
        assert hot.any(axis=1).sum() > 25 and hot.any(axis=0).sum() > 25
        rl.unload_image(img)
        rl.end_drawing()
    # Check actual surface illumination independent of the flash sprite.
    wall = gl3d.make_model([(-3,0,0),(3,0,0),(3,5,0),(-3,0,0),(3,5,0),(-3,5,0)],
                           np.tile([.67,-4096.5], (6,1)), np.tile([100,100,100,255], (6,1)))
    gl3d.apply_building_detail(wall, 17)
    gl3d.set_sun((.1,.5,.86), .92, np.eye(4), .001, .0001)
    cam = rl.Camera3D((0,2.5,6), (0,2.5,0), (0,1,0), 42, 0)
    samples = []
    for fires in ((), ((0., 2.5, 2., 2.),), ()):
        gl3d.weather_frame(cam.position, 0., 0., 0., 1., hour=13., fires=fires)
        rl.begin_drawing()
        rl.clear_background(rl.BLACK)
        rl.begin_mode_3d(cam)
        rl.draw_mesh(wall.meshes[0], wall.materials[0], rl.matrix_identity())
        rl.end_mode_3d()
        img = rl.load_image_from_screen()
        pixels = np.frombuffer(rl.ffi.buffer(img.data, img.width * img.height * 4), np.uint8).reshape(img.height, img.width, 4)
        samples.append(pixels[120:200,200:280,:3].mean(axis=(0,1)))
        rl.unload_image(img)
        rl.end_drawing()
    assert samples[1][0] > samples[0][0] + 20
    assert np.allclose(samples[0], samples[2])
    gl3d.free_model(wall)
    check_heat()
    rl.close_window()


if __name__ == "__main__":
    test_emissions()
    test_water()
    test_blast()
    test_hose()
    test_spray_budget()
    if "--render" in sys.argv:
        render()
    print("Particles OK")
