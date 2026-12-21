"""Check the night sky after the city tint and filmic curve with HDR disabled."""
import os
from pathlib import Path
import sys
import numpy as np
import pyray as rl

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
os.environ["SK242_RENDERER"] = "v2"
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
    rl.set_shader_value(film,rl.get_shader_location(film,"darkK"),rl.ffi.new("float *",1.),rl.SHADER_UNIFORM_FLOAT)
    v = rl.Vector3
    eye = v(3159,12,1328)
    cam = rl.Camera3D(eye,rl.vector3_add(eye,v(*sunshadow.MOON_L)),v(0,1,0),58.,0)
    tint = rl.Color(*(int(x*255) for x in sunshadow.sun_city_tint(23.,1.)),255)

    def draw(t, cover, hdr=False, hour=23.):
        sky.hdr_adapt = hdr
        rl.begin_texture_mode(scene)
        sky.sky(cam,float(hour==23.),hour,t,w,h,cover)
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

    for cover in (0.,.4):
        a,b = draw(12.,cover),draw(37.,cover)
        np.testing.assert_array_equal(a,draw(12.,cover,True))
        delta = np.abs(a.astype(float)-b) @ [.2126,.7152,.0722]
        levels = np.percentile(delta,[90,99])
        print("cover, moving sky luminance p90/p99",cover,levels)
        assert levels[0]>5 and levels[1]>12
    # Moving the moon must leave every daylight pixel unchanged.
    for hour in (6.,13.,20.):
        original = sunshadow.MOON_L
        a = draw(12.,0.,hour=hour)
        try:
            sunshadow.MOON_L = -original
            np.testing.assert_array_equal(a,draw(12.,0.,hour=hour))
        finally:
            sunshadow.MOON_L = original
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
