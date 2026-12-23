"""Numerical lighting checks and paired GL timings for character shading."""
import ctypes
import math
import os
from pathlib import Path
import sys
import numpy as np
import pyray as rl
import raylib as RL

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
os.environ["SK242_RENDERER"] = "v2"
import gl3d
from renderer_v2 import shader
from renderer_v2.native import gl, U, P, I
from sunshadow import sky_fill


def check_panes():
    # The procedural glaz swatch spans .24 to .28. Test coverage and
    # scheduled occupancy across 128 separate bays, including a bright trim.
    fs = "#version 330\nuniform sampler2D texture0; out vec4 finalColor;\n"
    fs += shader("surface.glsl") + shader("opening.glsl") + """
void main(){
    vec3 p=vec3(gl_FragCoord.x*3.4,1.,0.);
    float lum=gl_FragCoord.y<1. ? .24 : gl_FragCoord.y<2. ? .28 : .95;
    vec3 d=openingData(p,vec3(0,0,1),vec2(.5),lum);
    float seed=d.g/max(.0001,d.r);
    finalColor=vec4(d.r,roomLight(seed,.68,false).r*d.r,roomLight(seed,.09,false).r*d.r,1.);
}"""
    program = rl.load_shader_from_memory(rl.ffi.NULL,fs)
    assert program.id != rl.rl_get_shader_id_default()
    rt = rl.load_render_texture(128,3)
    from lightmap import window_phase
    loc = rl.get_shader_location(program,"windowPhase")
    def sample(hour,day):
        rl.set_shader_value(program,loc,rl.ffi.new("float[2]",window_phase(hour,day)),rl.SHADER_UNIFORM_VEC2)
        rl.begin_texture_mode(rt)
        rl.begin_shader_mode(program)
        rl.draw_rectangle(0,0,128,3,rl.Color(64,64,64,255))
        rl.end_shader_mode()
        rl.end_texture_mode()
        img = rl.load_image_from_texture(rt.texture)
        values = np.frombuffer(rl.ffi.buffer(img.data,128*3*4),np.uint8).reshape(3,128,4).copy()
        rl.unload_image(img)
        return values
    values = sample(21,0)
    assert np.count_nonzero((values[0,:,1]>3)!=(sample(21,1)[0,:,1]>3)) > 40
    np.testing.assert_array_equal(values,sample(21,0))
    lit = (values[:,:,1:3]>3).sum(1)
    print("Occupied evening and overnight",lit.tolist())
    assert np.all(lit[:2,0]>60) and np.all(lit[:2,1]<28) and not lit[2].any()
    rl.unload_render_texture(rt)
    rl.unload_shader(program)


def check_grass():
    import grass
    sh = rl.load_shader_from_memory(grass.GRASS_VS,grass.GRASS_FS)
    assert sh.id not in (0,rl.rl_get_shader_id_default())
    gl3d._sun_register(sh)
    gl3d.weather_frame(rl.Vector3(0,0,4),0.,0.,1.,1.,hour=23.)
    for name,value,kind in (("camPos",[0.,0.,4.],rl.SHADER_UNIFORM_VEC3),
                            ("fadeRange",[10.,20.],rl.SHADER_UNIFORM_VEC2)):
        rl.set_shader_value(sh,rl.get_shader_location(sh,name),rl.ffi.new("float[]",value),kind)
    uv = np.array([[-1,-1],[1,-1],[1,1],[-1,-1],[1,1],[-1,1]],np.float32)
    model = gl3d.make_model(np.zeros((6,3),np.float32),uv,np.tile([90,140,60,115],(6,1)))
    model.materials[0].shader = sh
    rt = rl.load_render_texture(32,32)
    levels = []
    for mode in range(3):
        gl3d.set_lamps([(0,5,0,15)] if mode==1 else [],1.,(1.,1.,1.))
        gl3d.set_spots([(0,1,-5,20,0,1,.4,1,(1.,1.,1.),(),0)] if mode==2 else [])
        rl.begin_texture_mode(rt)
        rl.clear_background(rl.BLACK)
        rl.begin_mode_3d(rl.Camera3D(rl.Vector3(0,.35,4),rl.Vector3(0,.35,0),rl.Vector3(0,1,0),35,0))
        RL.DrawMesh(model.meshes[0],model.materials[0],rl.matrix_identity())
        rl.end_mode_3d()
        rl.end_texture_mode()
        img = rl.load_image_from_texture(rt.texture)
        levels.append(rl.get_image_color(img,16,16).r)
        rl.unload_image(img)
    print("Grass red channel, ambient/lamp/headlight",levels)
    assert 0 < levels[0] < min(levels[1:])-10
    gl3d._sun_shaders.pop()
    gl3d.free_model(model)
    rl.unload_render_texture(rt)
    rl.unload_shader(sh)
    gl3d.set_spots([])


def check_facade():
    import surfacepack
    v = rl.Vector3
    rt = rl.load_render_texture(256,256)
    wall = gl3d.make_model([(-3,0,0),(3,0,0),(3,5,0),(-3,0,0),(3,5,0),(-3,5,0)],
                           np.tile([.67,-4096.5],(6,1)),np.tile([150,140,130,255],(6,1)))
    gl3d.apply_building_detail(wall,17)
    gl3d.set_sun((.1,.5,.86),.92,np.eye(4),.001,.0001)
    def sample(mode,distance):
        surfacepack.select(mode)
        surfacepack.bind(wall)
        assert bool(wall.materials[0].maps[surfacepack.ATLAS_MAP].texture.id)==bool(mode)
        camera = rl.Camera3D(v(0,2.5,distance),v(0,2.5,0),v(0,1,0),math.degrees(2*math.atan(2./distance)),0)
        gl3d.weather_frame(camera.position,0.,0.,0.,1.,hour=13.)
        rl.begin_texture_mode(rt)
        rl.clear_background(rl.BLACK)
        rl.begin_mode_3d(camera)
        RL.DrawMesh(wall.meshes[0],wall.materials[0],rl.matrix_identity())
        rl.end_mode_3d()
        rl.end_texture_mode()
        img = rl.load_image_from_texture(rt.texture)
        pixels = np.frombuffer(rl.ffi.buffer(img.data,256*256*4),np.uint8).reshape(256,256,4)[16:-16,16:-16,:3].astype(float)
        rl.unload_image(img)
        assert pixels.mean()>5
        return pixels
    near,far = sample(0,6),sample(0,110)
    change = np.abs(sample(2,6)-near).mean(),np.abs(sample(2,110)-far).mean()
    print("Expanded facade near/far mean RGB change",change)
    assert change[0]>2 and change[1]<.1
    surfacepack.select(0)
    surfacepack.bind(wall)
    gl3d.free_model(wall)
    rl.unload_render_texture(rt)


def timing():
    rt = rl.load_render_texture(800,450)
    v = rl.Vector3
    camera = rl.Camera3D(v(0,1,4),v(0,1,0),v(0,1,0),43,0)
    query = U()
    gl("glGenQueries",None,I,P)(1,ctypes.byref(query))
    begin = gl("glBeginQuery",None,U,U)
    end = gl("glEndQuery",None,U)
    result = gl("glGetQueryObjectui64v",None,U,U,P)
    gl3d.weather_frame(camera.position,.8,.8,.2,1.,hour=17.)
    for tier in (1,2,3):
        data,_ = gl3d.ped_visual(100,0,12,0,tier,with_normals=True)
        assert np.isfinite(data[3]).all() and len(data[3]) == len(data[0])
        pair = [gl3d.object_detail(gl3d.make_model(*data[:n]),"character") for n in (3,4)]
        assert [m.materials[0].maps[1].color.a for m in pair] == [255,0]
        times = [[],[]]
        matrices = [rl.matrix_translate((i-3.5)*.8,0,0) for i in range(8)]
        for i in range(48):
            mode = (i+i//2)%2
            m = pair[mode]
            rl.begin_texture_mode(rt)
            rl.clear_background(rl.BLACK)
            rl.begin_mode_3d(camera)
            begin(0x88BF,query)
            for transform in matrices:
                RL.DrawMesh(m.meshes[0],m.materials[0],transform)
            end(0x88BF)
            rl.end_mode_3d()
            rl.end_texture_mode()
            ns = ctypes.c_uint64()
            result(query,0x8866,ctypes.byref(ns))
            if i>=8:
                times[mode].append(ns.value/1e6)
        print("Tier",tier,"eight actors flat/smooth median GPU ms",np.median(times,axis=1))
        assert np.min(times)>0
        for model in pair:
            gl3d.free_model(model)
    gl("glDeleteQueries",None,I,P)(1,ctypes.byref(query))
    rl.unload_render_texture(rt)
    assert all(m.meshes[0].vboId[2] for m in gl3d.umbrella_models())


if __name__=="__main__":
    for cover in (0.,.5,1.):
        weights = [sky_fill(math.radians(d),cover) for d in range(-90,91)]
        assert min(weights)>0 and max(weights)<1 and np.all(np.diff(weights)>=0)
    rl.set_config_flags(rl.FLAG_WINDOW_HIDDEN)
    rl.init_window(800,450,"V2 material tests")
    try:
        check_panes()
        check_grass()
        timing()
        check_facade()
    finally:
        rl.close_window()
