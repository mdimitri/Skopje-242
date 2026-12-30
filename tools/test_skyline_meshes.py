"""Matched GPU views of an installed Ultra building, including the capture fallback."""
from pathlib import Path
import json
import math
import sys
import time
from types import SimpleNamespace

import numpy as np
from PIL import Image
from test_building_lod import pixels, rl, lod
import ultrabld
import gl3d
from render import Frustum
from renderer_v2.skyline_meshes import SkylineMeshes
from renderer_v2.native import gl


def check_clusters():
    from renderer_v2.clusters import clusters
    # More than one leaf. Subpixel triangles joined along a long strip must
    # survive as a unit. The isolated lit triangle must survive every cut too.
    strip = [(i*.04,(i%2)*.02,0.) for i in range(260)]
    pos = np.array([strip[i+j] for i in range(258) for j in range(3)] +
                   [(x+dx,y,0.) for x in (20.,21.) for dx,y in ((0.,0.),(.01,0.),(0.,.01))],np.float32)
    uv = np.zeros((len(pos),2),np.float32)
    uv[-3:,1] = -4097.25
    col = np.arange(len(pos)*4,dtype=np.uint8).reshape(-1,4)
    streams,bounds = clusters((pos,uv,col))
    from unittest.mock import patch
    with patch("renderer_v2.clusters.kernels",None):
        reference, expected = clusters((pos,uv,col))
    np.testing.assert_array_equal(bounds,expected)
    for actual, baseline in zip(streams,reference):
        np.testing.assert_array_equal(actual,baseline)
    assert len(bounds)==3
    assert bounds[:,7].sum()==len(pos)
    assert np.count_nonzero(bounds[:,8:]>=.015)*3==len(pos)-3
    assert np.count_nonzero(bounds[:,8:]>=.014)*3==len(pos)
    assert np.all(bounds[:,8:-1]>=bounds[:,9:])
    for row in bounds:
        start, count = int(row[3]),int(row[7])
        points = streams[0][start:start+count]
        assert np.all(points>=row[:3]) and np.all(points<=row[4:7])
    for src,dst in zip((pos,uv,col),streams):
        assert sorted(map(bytes,src.reshape(-1,3,src.shape[1])))==sorted(map(bytes,dst.reshape(-1,3,dst.shape[1])))


def check_flight():
    # The museum competes with nearer, off-axis chunks in a busy city view.
    scene = SkylineMeshes.__new__(SkylineMeshes)
    scene.prefetch = None
    scene.world = SimpleNamespace(chunk=120)
    scene.ready, scene.pending, scene.selected, scene.order = {}, None, set(), []
    scene.sites = {(4,0): ([((534.,21.,55.),48.)],1233909,[])}
    for i in range(8):
        scene.sites[(i,5)] = ([((i*120.+60.,20.,660.),50.)],1150000,[])
    for d in (400,700,1100,1500,1100,700,400):
        cam = rl.Camera3D(rl.Vector3(534.-.66*d,21.+.36*d,55.+.751265*d),
                          rl.Vector3(534,21,55),rl.Vector3(0,1,0),68.,0)
        scene.select(scene.sites,{},Frustum(cam,16/9,4650),1930.)
        assert (4,0) in scene.selected, (d,scene.order)
        assert sum(scene.sites[k][1] for k in scene.selected)<=8000000


def main():
    check_clusters()
    root = Path(__file__).resolve().parents[1]
    path = next((root/"assets/buildings").glob((sys.argv[1] if len(sys.argv)>1 else "osm_1001530936*")+"/*.glb"),None)
    if path is None:
        print("SKIP missing installed Ultra fixture")
        return
    cache = Path(ultrabld.CACHE)/ultrabld._key(path)
    meta = cache.with_suffix(".json")
    if not meta.exists():
        print("SKIP missing baked Ultra fixture")
        return
    item, = json.loads(meta.read_text(encoding="utf-8"))["items"]
    lo, hi = np.array(item["lo"]), np.array(item["hi"])
    center = (lo+hi)*.5
    lo,hi = lo-center,hi-center
    count = item["mats"]["17"][1]
    key = (0,0)
    world = SimpleNamespace(chunk=120)
    virtual = world._ultra = ultrabld._Virtual(world)
    entry = ("bin",str(cache.with_suffix(".bin")),0,count,-center)
    off = virtual.add(None,[],[entry])
    world.mesh_arrays = lambda off,n: virtual.get(off)
    world.chunks = {key:{"m":{17:(off,count)},"lod":[(lo,hi,[(17,0,count)])]}}
    rl.set_trace_log_level(rl.LOG_WARNING)
    rl.set_config_flags(rl.FLAG_WINDOW_HIDDEN)
    rl.init_window(1080,1080,"Skyline detail comparison")
    check_flight()
    rt = rl.load_render_texture(1080,1080)
    tex = rl.Texture(rl.rl_get_texture_id_default(),1,1,1,7)
    scene = SkylineMeshes(world,{"A":tex})
    captures = lod.Captures(world,{"A":tex})
    full = gl3d.make_model(*virtual.get(off))
    gl3d.set_texture(full,tex)
    gl3d.apply_building_detail(full,17)
    assert gl3d.building_detail()
    frames = []
    try:
        for i in range(500):
            captures.next_capture = 0.
            captures.prepare([key],100)
            if key in captures._chunk_groups:
                break
            time.sleep(.005)
        assert key in captures._chunk_groups
        for distance,angle,dark in ((240,.5,0.),(380,1.3,0.),(320,-.5,1.)):
            eye = rl.Vector3(distance*math.sin(angle),distance*.15,distance*math.cos(angle))
            cam = rl.Camera3D(eye,rl.Vector3(),rl.Vector3(0,1,0),60.,0)
            fr = Frustum(cam,1.,1200)
            rl.rl_set_clip_planes(.13,32000.)
            gl3d.weather_frame(eye,0.,0.,dark,0.,hour=22 if dark else 12)
            scene.select([key],{},fr,710)
            for i in range(500):
                scene.advance()
                if key in scene.ready:
                    break
                time.sleep(.005)
            assert key in scene.selected and key in scene.ready, (distance,hi-lo)
            model = scene.ready[key][0]
            print(path.stem, distance, count//3, model.meshes[0].triangleCount, "clusters",len(scene.gpu.ranges) if scene.gpu else 0)
            def draw(mode):
                if mode==0:
                    rl.draw_mesh(full.meshes[0],full.materials[0],scene.ident)
                elif mode==1:
                    assert captures.draw(key,cam,dark,sprite_distance=1e9)
                elif mode==2:
                    scene.draw(key,fr)
                else:
                    rl.draw_mesh(model.meshes[0],model.materials[0],scene.ident)
            images = []
            for mode in range(4):
                rl.begin_texture_mode(rt)
                rl.clear_background(rl.Color(127,156,182,255))
                rl.begin_mode_3d(cam)
                rl.rl_disable_backface_culling()
                draw(mode)
                rl.end_mode_3d()
                rl.end_texture_mode()
                images.append(pixels(rt)[:,:,:3])
            ref, box, mid, plain = [im.astype(float) for im in images]
            mask = np.any(ref != [127,156,182],axis=2)
            assert mask.sum()>500
            errors = [np.abs(im-ref)[mask].mean() for im in (box,mid,plain)]
            print("RGB MAE box, clustered, ordinary reduced",np.round(errors,3))
            assert errors[1]<errors[0],errors
            frames.append(np.concatenate([im[380:700,380:700] for im in images[:3]],axis=1))
            rl.begin_texture_mode(rt)
            rl.begin_mode_3d(cam)
            rl.rl_disable_backface_culling()
            finish = gl("glFinish") if sys.platform=="win32" else lambda: None
            times = []
            for mode in range(4):
                draw(mode)
                finish()
                start = time.perf_counter()
                for _ in range(60):
                    rl.clear_background(rl.BLACK)
                    draw(mode)
                finish()
                times.append((time.perf_counter()-start)*1000/60)
            rl.end_mode_3d()
            rl.end_texture_mode()
            print("ms including clear, full/box/cluster/reduced",np.round(times,3))
        out = root/"output/building_lod"
        out.mkdir(parents=True,exist_ok=True)
        Image.fromarray(np.concatenate(frames)).save(out/(path.stem+".png"))
        scene.select([],{},fr,710)
        assert not scene.selected
    finally:
        scene.close()
        captures.close()
        gl3d.free_model(full)
        rl.unload_render_texture(rt)
        rl.close_window()


if __name__=="__main__":
    main()
