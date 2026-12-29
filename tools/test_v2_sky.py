"""Check twilight clouds and the night sky after the city tint and filmic curve with HDR disabled."""
import os
from pathlib import Path
import sys
from unittest.mock import patch
import numpy as np
import pyray as rl

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
from clock import GameClock
import gl3d
import present
import selfie
import sunshadow


def check():
    w,h = 320,180
    sky = selfie.Selfie.__new__(selfie.Selfie)
    scene = present._hdr_target(w,h)
    target = rl.load_render_texture(w,h)
    film = rl.load_shader_from_memory(rl.ffi.NULL,present.FS)
    assert film.id not in (0,rl.rl_get_shader_id_default())
    rl.set_shader_value(film,rl.get_shader_location(film,"px"),rl.ffi.new("float[]",[1/w,1/h]),rl.SHADER_UNIFORM_VEC2)
    v = rl.Vector3
    eye = v(3159,12,1328)
    cam = rl.Camera3D(eye,rl.vector3_add(eye,v(*sunshadow.moon_at(23.)[0])),v(0,1,0),58.,0)

    def draw(t, cover, hdr=False, hour=23.):
        sky.hdr_adapt = hdr
        dark = GameClock(hour).dark
        gl3d.weather_frame(eye,0.,0.,dark,t,hour=hour,cloud=cover)
        tint = rl.Color(*(int(x*255) for x in sunshadow.sun_city_tint(hour,dark)),255)
        rl.set_shader_value(film,rl.get_shader_location(film,"darkK"),rl.ffi.new("float *",dark),rl.SHADER_UNIFORM_FLOAT)
        rl.begin_texture_mode(scene)
        sky.sky(cam,dark,hour,t,w,h,cover)
        assert sky._sky_sh.id not in (0,rl.rl_get_shader_id_default())
        rl.begin_blend_mode(rl.BLEND_MULTIPLIED)
        rl.draw_rectangle(0,0,w,h,tint)
        rl.end_blend_mode()
        rl.end_texture_mode()
        rl.begin_texture_mode(target)
        rl.begin_shader_mode(film)
        rl.draw_texture_rec(scene.texture,rl.Rectangle(0,0,w,-h),rl.Vector2(0,0),rl.WHITE)
        rl.end_shader_mode()
        rl.end_texture_mode()
        img = rl.load_image_from_texture(target.texture)
        rgb = np.frombuffer(rl.ffi.buffer(img.data,w*h*4),np.uint8).reshape(h,w,4)[:,:,:3].copy()
        rl.unload_image(img)
        return rgb

    # Exercise every profile at the same drift time, so motion alone cannot pass.
    profiles = sunshadow._CLOUD_PATTERNS
    frames = []
    for i, profile in enumerate(profiles):
        t = 120.*i
        for cover in (0., .72, 1.):
            for boundary in (t, t+30.):
                np.testing.assert_allclose(sunshadow.cloud_pattern(boundary-.001, cover),
                                           sunshadow.cloud_pattern(boundary+.001, cover), atol=1e-7)
        np.testing.assert_allclose(sunshadow.cloud_pattern(t, 0.), profile)
        with patch.object(sunshadow, "cloud_pattern", return_value=profile):
            frame = draw(12., 0., hour=13.)
            np.testing.assert_allclose(gl3d._wet_state["cloudShape"], profile)
            assert all(np.mean(np.abs(frame.astype(float)-other)) > .5 for other in frames)
            frames.append(frame)
    for cover in (0.,.4):
        a,b = draw(12.,cover),draw(37.,cover)
        np.testing.assert_array_equal(a,draw(12.,cover,True))
        delta = np.abs(a.astype(float)-b) @ [.2126,.7152,.0722]
        levels = np.percentile(delta,[90,99])
        print("cover, moving sky luminance p90/p99",cover,levels)
        assert levels[0]>5 and levels[1]>12
    # Moving the moon must leave every daylight pixel unchanged.
    for hour in (6.,13.,20.):
        sky.day = 0
        a = draw(12.,0.,hour=hour)
        sky.day = 15
        np.testing.assert_array_equal(a,draw(12.,0.,hour=hour))
    # Isolate the cloud contribution while the solar disc is behind the ridge.
    for hour in (5.8,20.12):
        direction,el = sunshadow.sun_at(hour)
        assert sunshadow.ridge_clearance(direction,el,eye.y) < 0
        cam.target = rl.vector3_add(eye,v(direction[0],.29,direction[2]))
        warm = draw(12.,.22,hour=hour).astype(float)
        with patch.object(selfie,"_cloud_sun",return_value=(0.,0.,0.,0.)):
            delta = warm-draw(12.,.22,hour=hour)
        change = delta[:,:,0]-delta[:,:,2]
        print("Twilight red minus blue change p95",hour,np.percentile(change,95))
        assert np.percentile(change,95)>5
    # Compare the same strip below the skyline looking toward and away from the Sun.
    for hour in (5.8,6.1,19.65,20.12):
        direction,_ = sunshadow.sun_at(hour,shadow=False)
        def ridge(side):
            cam.target = rl.vector3_add(eye,v(side*direction[0],.29,side*direction[2]))
            return draw(12.,.22,hour=hour)[38:44,120:200].mean(axis=(0,1))
        shadow,lit = ridge(1),ridge(-1)
        print("Ridge RGB toward/away from sun",hour,shadow,lit)
        assert 0.25*lit[0] < shadow[0] < 0.75*lit[0]
    for hour,cover in ((13.,0.),(23.,0.),(5.8,1.)):
        assert selfie._cloud_sun(sunshadow.sun_at(hour)[1],sunshadow.sun_color(hour),cover)[3]==0.
    rl.unload_texture(sky._stars)
    rl.unload_texture(sky._sky_tex)
    rl.unload_shader(sky._sky_sh)
    rl.unload_shader(film)
    rl.unload_render_texture(scene)
    rl.unload_render_texture(target)


if __name__=="__main__":
    rl.set_config_flags(rl.FLAG_WINDOW_HIDDEN)
    rl.init_window(320,180,"V2 sky")
    try:
        check()
    finally:
        rl.close_window()
