"""Numerical GPU check of second attachment, pose reset, upsampling and resize."""
import os
from pathlib import Path
import sys
import numpy as np
import pyray as rl

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
import gl3d
import present


def sample(texture):
    img=rl.load_image_from_texture(texture)
    try:
        assert img.format==rl.PIXELFORMAT_UNCOMPRESSED_R16G16B16A16
        buf=rl.ffi.buffer(img.data,img.width*img.height*8)
        return np.frombuffer(buf,np.float16).reshape(img.height,img.width,4)[img.height//2,img.width//2].copy()
    finally:
        rl.unload_image(img)


def check():
    p=present.Present()
    v=rl.Vector3
    cam=rl.Camera3D(v(0,0,5),v(0,0,0),v(0,1,0),60,0)
    model=gl3d.make_model([(-4,-3,0),(4,-3,0),(0,4,0)],np.zeros((3,2)),np.full((3,4),255))
    gl3d.object_detail(model,"character")
    from renderer_v2.motion import TOPOLOGY
    bent=gl3d.make_model([(-4,-3,0),(4,-3,0),(1,4,0)],np.zeros((3,2)),np.full((3,4),255))
    gl3d.object_detail(bent,"character")
    for frame in range(7):
        p.activate(240,150,frame<3)
        p.hdr_adapt = 1 <= frame <= 3
        rl.begin_drawing()
        p.begin(True)
        if frame<3:
            assert p.facade_offset() is None  # reconstruction already shifts the scene
        elif frame==3:
            grid=np.array([p.facade_offset() for _ in range(16)])*[120,75]
            assert len(np.unique(grid,axis=0))==16
            np.testing.assert_allclose(grid.mean(0),0,atol=1e-7)
            for block in grid.reshape(4,4,2):
                assert len(np.unique(np.sign(block),axis=0))==4
            np.testing.assert_allclose(np.array(p.facade_offset())*[120,75],grid[0])
        assert p.ui.texture.width==240
        assert p.rt.texture.width==(160 if frame<3 else 240)
        rl.rl_set_clip_planes(.2,100.)
        rl.begin_mode_3d(cam)
        vp=rl.matrix_multiply(rl.rl_get_matrix_modelview(),rl.rl_get_matrix_projection())
        p.motion.begin(vp)
        transform=rl.matrix_translate(-1 if frame==0 else 0,0,0)
        active = bent if frame in (4,5) else model
        if frame>=3:
            TOPOLOGY[active.meshes[0].vaoId] = (1,3)
        if frame in (4,5):
            p.motion.begin_pass()
        p.motion.draw(active.meshes[0],active.materials[0],transform,"car",4 if frame==5 else max(1,frame))
        if frame in (4,5):
            p.motion.end_pass()
        if frame in (4,6) and sys.platform == "win32":
            from renderer_v2.native import gl, c, U, P, I
            attr = gl("glGetVertexAttribiv",None,U,U,P)
            rl.rl_enable_vertex_array(active.meshes[0].vaoId)
            enabled, buffer = I(-1), I()
            attr(7,0x8622,c.byref(enabled))  # GL_VERTEX_ATTRIB_ARRAY_ENABLED
            attr(7,0x889F,c.byref(buffer))   # GL_VERTEX_ATTRIB_ARRAY_BUFFER_BINDING
            rl.rl_disable_vertex_array()
            assert enabled.value == 0 and buffer.value == active.meshes[0].vboId[0]
        rl.end_mode_3d()
        p.camera=(vp,(.2,100.),False,cam.position,v(0,0,-1),0,0.,0.)
        p.ui_layer()
        p.end(False,False)
        rl.end_drawing()
        assert (p.meter is not None) == p.hdr_adapt
        motion=sample(p.motion_tex)
        print(frame,motion)
        if frame==1:
            np.testing.assert_allclose(motion,[.392,.5,5.,1.],atol=.01)
        elif frame==4:
            assert .44<motion[0]<.47 and motion[2]==5
        elif frame==5:
            np.testing.assert_allclose(motion,[.5,.5,5.,1.],atol=.01)
        elif frame==6:
            assert .53<motion[0]<.56 and motion[2]==5
        else:
            assert motion[2]<0
        assert p.resolved.width==240 and p.resolved.height==150
        assert abs(float(sample(p.resolved)[3])-5.)<.1
    gl3d.free_model(bent)
    from renderer_v2.motion import LIVE
    vao = model.meshes[0].vaoId
    p.motion.retired.append(model)
    assert vao in LIVE
    p.motion.release_retired()
    assert vao not in LIVE and vao not in TOPOLOGY
    for factory, frames in ((gl3d.bird_model, (4,5)),(gl3d.dog_model, (0,1))):
        pair = [factory(0,i) for i in frames]
        a,b = (TOPOLOGY[m.meshes[0].vaoId] for m in pair)
        assert a == b
        for m in pair:
            gl3d.free_model(m)
    # Synthetic bright and dark scenes. Advance the clock without sleeping.
    tex = present._hdr_target(32,18)
    values = []
    for value in (2.,2.,2.,2.,.035,.035,.035):
        data = np.full((18,32,4),value,np.float16)
        rl.update_texture(tex.texture,rl.ffi.cast("void *",data.ctypes.data))
        if p.resolve.meter_time is not None:
            p.resolve.meter_time -= .10
        values.append(float(sample(p.resolve.exposure(tex.texture,present._hdr_target))[0]))
    print("Adaptation", values)
    assert values[0] == 1 and .6<values[3]<.95
    assert np.all(np.diff(values[:4])<0) and np.all(np.diff(values[3:])>0)
    # Compare final display pixels, including sampler binding and the filmic pass.
    meter = p.resolve.exposure(tex.texture,present._hdr_target)
    data[:,:,:3] = .4
    data[:,16:,:3] = .91
    data[:,:,3] = 1.
    rl.update_texture(tex.texture,rl.ffi.cast("void *",data.ctypes.data))
    display = rl.load_render_texture(32,18)
    sh = rl.load_shader_from_memory(present.Present._VS,present.FS)
    levels = []
    for p.meter in (None,meter):
        rl.begin_texture_mode(display)
        rl.clear_background(rl.BLACK)
        rl.begin_shader_mode(sh)
        p._bind_bloom(sh,None)
        rl.draw_texture(tex.texture,0,0,rl.WHITE)
        rl.end_shader_mode()
        rl.end_texture_mode()
        image = rl.load_image_from_texture(display.texture)
        levels.append([rl.get_image_color(image,x,9).r for x in (8,24)])
        rl.unload_image(image)
    print("Midtone and source, fixed/adaptive",levels)
    assert levels[1][0]<levels[0][0]-5 and levels[1][1]>levels[0][1]+5
    rl.unload_shader(sh)
    rl.unload_render_texture(display)
    rl.unload_render_texture(tex)
    p.resolve.close()
    rl.rl_unload_texture(p.motion_tex.id)
    rl.rl_unload_texture(p.depth)
    rl.unload_render_texture(p.ui)
    rl.unload_render_texture(p.rt)
    print("PASS motion and reconstruction")


if __name__=="__main__":
    rl.set_config_flags(rl.FLAG_WINDOW_HIDDEN)
    rl.init_window(320,180,"V2 motion")
    try:
        check()
    finally:
        rl.close_window()
