"""Source coverage, page boundaries and GPU owner exclusion on a real GL context."""
from types import SimpleNamespace
import numpy as np
from test_building_lod import pixels,rl
from renderer_v2 import exteriors,geometry
from render import Frustum
import gl3d


def quad(x,w):
    return [(x+u*w,v*w,0) for u,v in ((-1,-1),(1,-1),(1,1),(1,1),(-1,1),(-1,-1))]


def fixture():
    # Keep both halves of a panel, the tiny emissive sign and the main wall.
    # An unrelated prop lives in the middle of the same raw vertex buffer.
    pos = np.array(quad(0,.01)+quad(50,5)+quad(-2,1)+quad(-2,.01),np.float32)
    uv = np.full((len(pos),2),(.82,-4096.5),np.float32)
    uv[-6:,1] = -4097.25
    col = np.full((len(pos),4),255,np.uint8)
    col[:,0] = np.arange(len(pos))
    pos = np.tile(pos,(12,1))
    uv = np.tile(uv,(12,1))
    col = np.tile(col,(12,1))
    spans = [(17,i+start,n) for i in range(0,len(pos),24) for start,n in ((0,6),(12,12))]
    record = ([-3,-1,0],[1,1,0],spans)
    ch = {"lod":[record],"m":{17:(0,len(pos))}}
    w = SimpleNamespace(chunks={(0,0):ch},mesh_arrays=lambda *_:(pos,uv,col),manifest_sig=lambda:None)
    keys,pages = exteriors.build(w)
    bounds,streams = pages[17]
    assert len(bounds)==1 and keys==[(0,0)]
    counts = bounds[0,8:]
    assert counts[-1]==144 and counts[0]==0 and np.all(counts[1:]>=counts[:-1])
    assert np.all(counts%6==0)
    for arr,original in zip(streams,(pos,uv,col)):
        np.testing.assert_array_equal(arr[:6],original[12:18])
        np.testing.assert_array_equal(arr[-6:],original[18:24])
    assert np.max(streams[0][:,0])<0
    return bounds,streams


def check_gpu(bounds,streams):
    rl.set_trace_log_level(rl.LOG_WARNING)
    rl.set_config_flags(rl.FLAG_WINDOW_HIDDEN)
    rl.init_window(640,360,"Building owners")
    rt = rl.load_render_texture(640,360)
    eye = rl.Vector3(0,0,10)
    cam = rl.Camera3D(eye,rl.Vector3(),rl.Vector3(0,1,0),60.,0)
    fr = Frustum(cam,16/9,4630.)
    gl3d.weather_frame(eye,0.,0.,0.,0.,hour=13)
    # Two distinct materials and owners exercise the GPU counter offsets.
    right = bounds.copy()
    right[0,7] = 1
    right.view(np.float32)[0,[0,4]] = [-1.,3.]
    flipped = streams[0].copy()
    flipped[:,0] *= -1
    pages = {17:(bounds,streams),13:(right,(flipped,*streams[1:]))}
    colours = []
    tex = rl.Texture(rl.rl_get_texture_id_default(),1,1,1,7)
    for native in (False,True):
        geometry.ACTIVE = geometry.Scene() if native else None
        scene = exteriors.ExteriorDraw(([(0,0),(1,0)],pages),{"A":tex},lambda:None)
        scene.fade[0:4] = [0.,0.,1930.,4630.]
        try:
            for omit in (set(),{(1,0)},{(0,0)},{(0,0),(1,0)},set()):
                scene.omit = omit
                rl.begin_texture_mode(rt)
                rl.clear_background(rl.BLACK)
                rl.begin_mode_3d(cam)
                rl.rl_disable_backface_culling()
                scene.draw(fr)
                rl.end_mode_3d()
                rl.end_texture_mode()
                img = pixels(rt)[:,:,:3]
                for i,half in enumerate(np.split(img,2,axis=1)):
                    assert bool(half.any())==((i,0) not in omit)
                colours.append(img)
        finally:
            scene.close()
            if geometry.ACTIVE:
                geometry.ACTIVE.close()
                geometry.ACTIVE = None
    for a,b in zip(colours[:5],colours[5:]):
        np.testing.assert_array_equal(a,b)
    rl.unload_render_texture(rt)
    rl.close_window()


if __name__=="__main__":
    check_gpu(*fixture())
    print("exterior coverage and GPU ownership passed")
