"""Check actual atlas depth, light projection, and receiver shadows on the GPU."""
import os
from pathlib import Path
import sys
from types import SimpleNamespace

import numpy as np
import pyray as rl

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import farview
import gl3d
import present
from renderer_v2.reflections import Reflections
from renderer_v2.irradiance import bake, SIZE
from buildinglod import prism_vertices
from sunshadow import SunShadow
from renderer_v2 import shader
from renderer_v2.streaming import select


def check_tiles():
    from renderer_v2.shadows import lamp_tile, beam_tile
    tiles = [tile(i) for tile in (lamp_tile, beam_tile) for i in range(16)]
    for i, (x, y, size) in enumerate(tiles):
        assert min(x,y) >= 2048 and max(x,y)+size <= 4096
        for a,b,s in tiles[:i]:
            assert x+size <= a or a+s <= x or y+size <= b or b+s <= y
    far = farview.FarView(SimpleNamespace())
    try:
        children, parent = [(0,0), (0,1)], ("T",0,0)
        far.models[children[0]] = (None, None)
        assert far._resident([parent], set()) == children[:1]
        far.models[parent] = (None, None)
        assert far._resident(children, set()) == [parent]
        far.models[children[1]] = (None, None)
        assert far._resident(children, set()) == children
        assert far._resident([parent], set(children[:1])) == children[1:]
        t = SimpleNamespace(chunk=120, hx=2000, hy=2000, chunks={}, ground_y=lambda x,z:0.)
        far.w = t
        far._plan(0.,0.,900.,1730.)
        assert any(len(k)==3 for k in far._items)
        # Flight used to merge the museum into its parent before selection.
        far._ultra_tiles.add(("T",1,0))
        far._plan(-460.,1182.,900.,4630.,2700.)
        assert (4,0) in far._items and ("T",1,0) not in far._items
        far._plan(0.,0.,900.,1730.)
        for k in far._items:
            if len(k)==2:
                assert ("T", k[0]//3, k[1]//3) not in far._items
        expected = set(far._items)
        far.skyline = SimpleNamespace(exteriors=True,close=lambda:None)
        far.forest = SimpleNamespace(close=lambda:None)
        far._compatibility()
        assert far.captures is None
        far._pk = None
        far._plan(0.,0.,900.,1730.)
        assert set(far._items)==expected
        assert len(far._sp)==sum(len(k)==2 for k in expected)
        assert all(len(k)==2 for k in far._items[:len(far._sp)])
    finally:
        far.close()


def check_reflection():
    cache = Reflections(present._hdr_target)
    world = SimpleNamespace(hx=1600,hy=1600,th_v=lambda x,z:np.zeros_like(x),
                            buildings=[dict(h=20,ring=[(4,-18),(14,-18),(14,18),(4,18)])])
    sky,pitch = bake(world)
    assert sky[SIZE//2,SIZE//2,0]<.95 and sky[SIZE//2,SIZE//2,1]<0
    assert sky[SIZE//2+2*SIZE,SIZE//2,0]==1 and sky[0,0,0]==1
    cache.install_sky(sky,pitch)
    if sys.platform == "win32" and cache.target.texture.format == rl.PIXELFORMAT_UNCOMPRESSED_R16G16B16A16:
        from renderer_v2.irradiance import inputs, project_gpu, project
        from renderer_v2.native import gl, U, I, P
        texture = cache.target.texture
        world.th_v = lambda x,z: 240 + 15*np.sin(x/250.) + 20*np.cos(z/200.)
        world.lamps = [(4,8),(-12,10)]
        data = inputs(world)
        project_gpu(texture,*data)
        atlas = np.empty((texture.height,texture.width,4),np.float16)
        gl("glBindTexture",None,U,U)(0x0DE1,texture.id)
        gl("glGetTexImage",None,U,I,U,U,P)(0x0DE1,0,0x1908,0x140B,atlas.ctypes.data)
        gl("glBindTexture",None,U,U)(0x0DE1,0)
        expected,_ = project(*data)
        actual = atlas[700:700+len(expected),:SIZE]
        assert np.array_equal(expected[:3*SIZE,:,3],actual[:3*SIZE,:,3])
        assert np.allclose(expected,actual,rtol=0,atol=.001)
        cache.install_sky(sky,pitch)
    source = present._hdr_target(32,32)
    rt = rl.load_render_texture(4,4)
    cam = rl.Camera3D(rl.Vector3(0,0,0),rl.Vector3(0,0,-1),rl.Vector3(0,1,0),60,0)
    rl.begin_texture_mode(source)
    rl.begin_mode_3d(cam)
    vp = rl.matrix_multiply(rl.rl_get_matrix_modelview(),rl.rl_get_matrix_projection())
    rl.end_mode_3d()
    rl.end_texture_mode()
    # RGB is the reflected object. Five metres of eye depth must survive the HDR copy.
    plane = np.tile(np.float16([1,0,0,5]),(32,32,1))
    rl.update_texture(source.texture,rl.ffi.cast("void *",plane.ctypes.data))
    cache.capture(source.texture,(vp,(.1,100),False,cam.position,cam.target,42,0.,0.))
    fragment = "#version 330\n"+shader("reflection.glsl")+"""
out vec4 finalColor;
void main(){
    vec3 rgb=reflectedScene(vec3(0,0,1),vec3(0,0,-1),vec3(0,0,-1),.1);
    finalColor=vec4(rgb,1.);
}"""
    sh=rl.load_shader_from_memory(rl.ffi.NULL,fragment)
    assert sh.id not in (0,rl.rl_get_shader_id_default())
    gl3d._sun_register(sh)
    for key in (42,43):
        cache.prepare(cam,key)
        rl.begin_texture_mode(rt)
        rl.begin_shader_mode(sh)
        rl.set_shader_value_texture(sh,rl.get_shader_location(sh,"texture5"),cache.target.texture)
        rl.draw_rectangle(0,0,4,4,rl.WHITE)
        rl.end_shader_mode()
        rl.end_texture_mode()
        img=rl.load_image_from_texture(rt.texture)
        px=rl.get_image_color(img,2,2)
        print("reflection",key,px.r,px.b)
        assert (px.r>160 and px.b<95) if key==42 else (px.r==0 and px.b==255)
        rl.unload_image(img)
    box=prism_vertices((-4,-3,-14),(4,5,-10))
    model=gl3d.make_model(box,np.zeros((len(box),2)),np.tile([255,0,0,255],(len(box),1)))
    city=SimpleNamespace(tex=None,w=SimpleNamespace(chunk=120),roots={(0,0):model})
    for i in range(6):
        cache.prepare(cam,43,city)
        assert bool(cache.active)==(i==5)
    rl.begin_texture_mode(rt)
    rl.begin_shader_mode(sh)
    rl.set_shader_value_texture(sh,rl.get_shader_location(sh,"texture5"),cache.target.texture)
    rl.draw_rectangle(0,0,4,4,rl.WHITE)
    rl.end_shader_mode()
    rl.end_texture_mode()
    img=rl.load_image_from_texture(rt.texture)
    px=rl.get_image_color(img,2,2)
    print("offscreen reflection",px.r,px.b)
    assert px.r>100 and px.b<100
    rl.unload_image(img)
    # A rough wall only samples the cube, so its program has no reflectionEye.
    wet = rl.load_shader_from_memory(rl.ffi.NULL,"#version 330\n"+shader("reflection.glsl")+"""
out vec4 finalColor;
void main(){
    finalColor=vec4(rainFilm(vec3(.1),vec3(0,0,-1),vec3(0),vec3(0,0,-1),vec3(0,0,1),1.),1.);
}""")
    assert wet.id not in (0,rl.rl_get_shader_id_default())
    assert rl.get_shader_location(wet,"reflectionEye")==-1
    gl3d._sun_register(wet)
    cache.prepare(cam,43,city)
    rl.begin_texture_mode(rt)
    rl.begin_shader_mode(wet)
    rl.set_shader_value_texture(wet,rl.get_shader_location(wet,"texture5"),cache.target.texture)
    rl.draw_rectangle(0,0,4,4,rl.WHITE)
    rl.end_shader_mode()
    rl.end_texture_mode()
    img=rl.load_image_from_texture(rt.texture)
    px=rl.get_image_color(img,2,2)
    print("Rough wall",px.r,px.b)
    assert px.r>px.b
    rl.unload_image(img)
    gl3d._sun_shaders.pop()
    rl.unload_shader(wet)
    # A two metre move should refresh the six faces and crossfade, while
    # retaining the preceding probe at its own world-space origin.
    cam.position = rl.Vector3(2,0,0)
    for i in range(6):
        cache.prepare(cam,43,city)
    assert cache.active[0]==2 and cache.old[0]==0 and cache.blend==0.
    for i in range(3):
        cache.prepare(cam,43,city)
    assert abs(cache.blend-.5)<.001
    gl3d.free_model(model)
    cache.close()
    rl.unload_render_texture(source)
    rl.unload_render_texture(rt)


def check():
    lo, hi = (-3., 0., -3.), (3., 6., 3.)
    bounds = [(lo, hi)]
    for x, expected in [(0, 0), (68, 1), (132, 2), (210, 3)]:
        assert select(bounds, (x, 0, 0), ()) == (expected,)
    assert select(bounds, (46, 1, 0), (0,)) == (0,)
    assert select(bounds, (46, 1, 0), (1,)) == (1,)
    p = prism_vertices(lo, hi)
    model = gl3d.make_model(p, np.zeros((len(p),2)), np.full((len(p),4),255))
    world = SimpleNamespace(ground_y=lambda x,z: 0., chunk=120,
                            chunks={(0,0): {"bb": (-3,-3,3,3), "lod": [(lo, hi, [])]}})
    stream = SimpleNamespace(meshes={(0,0): ({1:model},0)}, mesh_loaded=1)
    shadow = SunShadow(world, stream)
    assert shadow.ok
    shadow.enabled = False
    shadow.update(13,0,0)
    assert gl3d._sun_state["farRadius"] == 0 and gl3d._sun_state["shd"][0] > .8
    shadow.enabled = True
    gl3d.set_spots([(14,2,-10,25,0,1,.4,1,(1,1,1),(),0)])
    gl3d.set_lamps([(0,10,0,20)],1,(1,1,1))
    shadow.update(13,0,0)
    assert shadow.strength > .8
    test = """#version 330
uniform vec3 SUNL;
uniform sampler2D texture3;
uniform mat4 lightVP;
uniform vec4 shd, wetInfo;
out vec4 finalColor;
""" + shader("shadows.glsl") + """
void main(){
    vec3 wp=vec3(gl_FragCoord.x<2.0 ? 0.0 : gl_FragCoord.x<3.0 ? 92.0 : 14.0,gl_FragCoord.y>2. ? .18 : 0.,0);
    finalColor=vec4(sunShadow(wp,vec3(0,1,0)),lampVisibility(wp,vec3(0,10,0)),headVisibility(0,0.,0.,15.),1);
}"""
    sh = rl.load_shader_from_memory(rl.ffi.NULL, test)
    assert sh.id not in (0,rl.rl_get_shader_id_default())
    gl3d._sun_register(sh)
    rt = rl.load_render_texture(4,4)
    rl.begin_texture_mode(rt)
    rl.begin_shader_mode(sh)
    rl.set_shader_value_texture(sh,rl.get_shader_location(sh,"texture3"),shadow.rt.texture)
    rl.draw_rectangle(0,0,4,4,rl.WHITE)
    rl.end_shader_mode()
    rl.end_texture_mode()
    img = rl.load_image_from_texture(rt.texture)
    a, b = [rl.get_image_color(img,i,1) for i in (0,3)]
    print("sun occlusion, lamp visibility", (a.r,a.g), (b.r,b.g))
    assert a.r > 150 and a.g < 70 and b.r < 10 and b.g > 245
    rl.unload_image(img)
    actors = [(model.meshes[0],rl.matrix_translate(x,0,0)) for x in (14,92)]
    renderer = SimpleNamespace(shadow_actors=lambda *_: actors)
    pair = actors.copy()
    # Exercise mixed VAOs and an MVP upload spanning two 64-draw batches.
    other = gl3d.make_model(p, np.zeros((len(p),2)), np.full((len(p),4),255))
    padding = [(other.meshes[0], rl.matrix_identity())]*64
    for visible in (pair, padding + pair, [], pair, []):
        expected = bool(visible)
        actors[:] = visible
        shadow.update(13,0,0,renderer=renderer)
        rl.begin_texture_mode(rt)
        rl.begin_shader_mode(sh)
        rl.set_shader_value_texture(sh,rl.get_shader_location(sh,"texture3"),shadow.rt.texture)
        rl.draw_rectangle(0,0,4,4,rl.WHITE)
        rl.end_shader_mode()
        rl.end_texture_mode()
        img = rl.load_image_from_texture(rt.texture)
        pixel = rl.get_image_color(img,3,1)
        mid = rl.get_image_color(img,2,1).r
        print("actor",expected,pixel.r,pixel.g,pixel.b,"middle",mid)
        walkway = rl.get_image_color(img,3,3).r
        assert (walkway>120)==expected
        assert mid > 150 if expected else mid < 10
        assert (pixel.b<100)==expected
        assert (pixel.r>120)==expected and (pixel.g<100)==expected
        rl.unload_image(img)
        actors.clear()
    rl.unload_render_texture(rt)
    shadow.atlas.close()
    gl3d.free_model(other)
    gl3d.free_model(model)
    rl.unload_render_texture(shadow.rt)


if __name__ == "__main__":
    rl.set_config_flags(rl.FLAG_WINDOW_HIDDEN)
    rl.init_window(320,180,"V2 shadows")
    try:
        check_tiles()
        check()
        check_reflection()
    finally:
        rl.close_window()
