"""Exercise the native hierarchy and read back its indirect commands in a real GL context."""
import numpy as np
from test_building_lod import pixels, rl
import gl3d
from frame_native import kernels
from render import Frustum
from renderer_v2.clusters import StaticDraw
from renderer_v2.native import gl, U, Z, P
from renderer_v2.submission import INDIRECT


def check_depth():
    # Two equal-sized clusters. Cover neither, one, both, then expose a slit.
    # An odd viewport also exercises partial edge tiles.
    from renderer_v2.clusters import ClusterDraw, clusters
    from types import SimpleNamespace
    from present import Present
    target = rl.load_render_texture(513,509)
    depth = Present._depth_tex(SimpleNamespace(rt=target,depth=0))
    gpu = ClusterDraw()
    tri = np.array([[-.45,-.5,0],[.45,-.5,0],[0,.5,0]], np.float32)
    pos = np.concatenate([np.tile(tri,(128,1))+np.float32([x,0,0]) for x in (-2.,2.)])
    arrays,bounds = clusters((pos,np.zeros((len(pos),2),np.float32),np.full((len(pos),4),255,np.uint8)))
    model = gl3d.make_model(*arrays)
    gl3d.set_texture(model,rl.Texture(rl.rl_get_texture_id_default(),1,1,1,7))
    gl3d.apply_building_detail(model,17)
    gpu.add(model,bounds)
    eye = rl.Vector3(0,0,10)
    cam = rl.Camera3D(eye,rl.Vector3(),rl.Vector3(0,1,0),60.,0)
    fr = Frustum(cam,513/509,1000.)
    gl3d.weather_frame(eye,0.,0.,0.,0.,hour=12)
    out = np.empty((2,4),np.uint32)
    try:
        for walls,expected in [((),2),(((-1.,2.),),1),(((0.,6.),),0),
                               (((-.91,4.14),(2.11,1.78)),1), ((),2)]:
            for direct in (True,False):
                rl.begin_texture_mode(target)
                rl.clear_background(rl.BLACK)
                rl.begin_mode_3d(cam)
                rl.rl_disable_backface_culling()
                for x,w in walls:
                    rl.draw_cube(rl.Vector3(x,0,4),w,4.,.05,rl.BLUE)
                rl.rl_draw_render_batch_active()
                if direct:
                    rl.draw_mesh(model.meshes[0],model.materials[0],rl.matrix_identity())
                else:
                    gpu.begin_depth(depth,513,509)
                    assert gpu.draw_model(model,fr)
                    gpu.end_depth()
                rl.end_mode_3d()
                rl.end_texture_mode()
                frame=pixels(target)
                if direct:
                    ref=frame
                else:
                    np.testing.assert_array_equal(frame,ref)
            gpu.bind(INDIRECT,gpu.output)
            gl("glGetBufferSubData",None,U,Z,Z,P)(INDIRECT,0,out.nbytes,out.ctypes.data)
            gpu.bind(INDIRECT,0)
            assert np.count_nonzero(out[:,0])==expected,(walls,out)
            print("visible",expected,"exact")
    finally:
        gpu.forget(model)
        gl3d.free_model(model)
        gpu.close()
        rl.rl_unload_texture(depth)
        rl.unload_render_texture(target)


def main():
    rl.set_trace_log_level(rl.LOG_WARNING)
    rl.set_config_flags(rl.FLAG_WINDOW_HIDDEN)
    rl.init_window(512,512,"cluster tree")
    check_depth()
    if not hasattr(kernels,"static_nodes"):
        print("SKIP static tree needs native frame extension")
        rl.close_window()
        return
    gpu = StaticDraw()
    # Full parent, empty parent, split parent with runs at both edges,
    # then a partial final leaf. Distinct colours make missing spans visible.
    offsets = [0]*32+[65]*32+[0,0,65,0,65,65]+[0]*26+[-65,0]
    rng = np.random.default_rng(42)
    pos = rng.uniform((-3,-3,-1),(3,3,1),(len(offsets)*128,1,3))
    pos[:,:,0] += np.repeat(offsets,128)[:,None]
    pos = (pos+np.array([[0,0,0],[.09,0,0],[0,.09,0]])).reshape(-1,3)[:-3].astype(np.float32)
    nodes = kernels.static_nodes(pos)
    assert nodes.shape==(4*33,8)
    for i, row in enumerate(nodes):
        start,count = int(row[3]),int(row[7])
        if count:
            pts = pos[start:start+count]
            np.testing.assert_array_equal(pts.min(0),row[:3])
            np.testing.assert_array_equal(pts.max(0),row[4:7])
    model = gl3d.make_model(pos,np.zeros((len(pos),2),np.float32),
                            rng.integers(40,255,(len(pos),4),dtype=np.uint8))
    gl3d.set_texture(model,rl.Texture(rl.rl_get_texture_id_default(),1,1,1,7))
    gl3d.apply_building_detail(model,17)
    gpu.add(model,nodes)
    target=rl.load_render_texture(512,512)
    try:
        for x in (0,-65,65):
            eye=rl.Vector3(x,0,10)
            cam=rl.Camera3D(eye,rl.Vector3(x,0,0),rl.Vector3(0,1,0),60.,0)
            fr=Frustum(cam,1.,1000.)
            gl3d.weather_frame(eye,0.,0.,float(x>0),0.,hour=22 if x>0 else 12)
            for direct in (True,False):
                rl.begin_texture_mode(target)
                rl.clear_background(rl.BLACK)
                rl.begin_mode_3d(cam)
                rl.rl_disable_backface_culling()
                if direct:
                    rl.draw_mesh(model.meshes[0],model.materials[0],rl.matrix_identity())
                else:
                    assert gpu.draw_model(model,fr)
                rl.end_mode_3d()
                rl.end_texture_mode()
                frame=pixels(target)
                if direct:
                    assert np.count_nonzero(frame[:,:,:3])>2000
                    ref=frame
                else:
                    np.testing.assert_array_equal(frame,ref)
            out=np.empty((128,4),np.uint32)
            gpu.bind(INDIRECT,gpu.output)
            gl("glGetBufferSubData",None,U,Z,Z,P)(INDIRECT,0,out.nbytes,out.ctypes.data)
            gpu.bind(INDIRECT,0)
            drawn=np.concatenate([np.arange(int(i),int(i+n)) for n,_,i,_ in out if n])
            visible=np.repeat(np.asarray(offsets)==x,384)[:len(pos)]
            np.testing.assert_array_equal(drawn,np.flatnonzero(visible))
            print(x,len(drawn),len(pos),"exact")
    finally:
        gl3d.free_model(model)
        assert not gpu.ranges
        gpu.close()
        rl.unload_render_texture(target)
        rl.close_window()


if __name__=="__main__":
    main()
