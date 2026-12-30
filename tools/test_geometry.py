"""Check GPU hierarchy cuts on a closed mesh and matched raylib frames."""
import sys
import numpy as np
from test_building_lod import pixels, rl
import gl3d
from renderer_v2 import geometry
from renderer_v2.native import gl, U, Z, P
from renderer_v2.submission import INDIRECT


def sphere(n=48):
    # A closed sphere forces group boundaries in two directions.
    lon = np.arange(n)*np.pi*2/n
    lat = np.arange(1,n)*np.pi/n
    pos = np.stack(np.broadcast_arrays(np.sin(lat[:,None])*np.cos(lon),np.cos(lat[:,None]),
                                        np.sin(lat[:,None])*np.sin(lon)),axis=-1).reshape(-1,3)
    pos = np.vstack([pos,[0,1,0],[0,-1,0]]).astype(np.float32)
    faces = []
    for i in range(n):
        j = (i+1)%n
        faces.append([-2,j,i])
        for k in range(n-2):
            a,b = k*n+i,k*n+j
            faces += [[a,b,a+n],[b,b+n,a+n]]
        faces.append([a+n,b+n,-1])
    points = pos[np.asarray(faces).ravel()]
    return points,np.zeros((len(points),2),np.float32),np.full((len(points),4),255,np.uint8),points


def check_cache():
    import tempfile
    from pathlib import Path
    with tempfile.TemporaryDirectory() as folder:
        root=Path(folder)
        cache=geometry.CookCache(root)
        a=sphere(32)
        result=cache.cook(a)
        assert cache.hits==0 and cache.misses==1
        assert geometry.CookCache(root).cook(a)==result
        assert cache.cook(a)==result and cache.hits==1
        path,=root.glob("*.bin")
        data=path.read_bytes()
        path.write_bytes(data[:-8])
        assert cache.cook(a)==result and cache.misses==2
        path.write_bytes(data[:-1]+bytes([data[-1]^1]))
        assert cache.cook(a)==result and cache.misses==3
        a[2][0,0]^=1
        cache.cook(a)
        assert cache.misses==4
        cache.version=b"x"*32
        cache.cook(a)
        assert cache.misses==5


def check_shell_atlas():
    import farview
    import skyline
    textures = gl3d.build_textures()
    pack = farview.shell_atlas(textures)
    image = rl.load_image_from_texture(pack)
    try:
        table = np.frombuffer(rl.ffi.buffer(image.data,2048*2048*4),np.uint8).reshape(2048,2048,4)
        for m in skyline.SHELL_MATS:
            x,y = m%4*512,m//4*512
            tile = table[y:y+512,x:x+512]
            np.testing.assert_array_equal(tile[:,256:],tile[:,:256])
            np.testing.assert_array_equal(tile[256:],tile[:256])
            alpha = tile[:,:,3].mean()/255
            print("Glass coverage",m,round(alpha,4))
            assert alpha==0 if m==2 else .025<alpha<.85
        shader,_ = farview.load_shader(shells=True)
        assert shader.id and shader.id!=rl.rl_get_shader_id_default()
    finally:
        rl.unload_image(image)
        rl.unload_texture(pack)
        for t in textures.values():
            rl.unload_texture(t)


def check_projection():
    from test_skyline_meshes import SkylineMeshes, SimpleNamespace, Frustum
    import math
    from time import perf_counter

    scene = SkylineMeshes.__new__(SkylineMeshes)
    scene.world = SimpleNamespace(chunk=120)
    scene.sites = {}
    rng = np.random.default_rng(42)
    for x in range(-10,11):
        for z in range(-10,11):
            boxes = [(((x+a)*120.,c*40.,(z+b)*120.),1.+d*76.) for a,b,c,d in rng.random((12,4))]
            scene.sites[x,z] = (boxes,int(rng.integers(10000,500000)),[])
    keys = list(scene.sites)+[(800,800)]
    scene.ultra = set(keys[::2])
    scene.selected = set(keys[1::3])
    table = geometry.SiteTable(scene.sites,scene.ultra,scene.world.chunk)
    near = set(keys[::5])
    times = []
    for angle in range(24):
        eye = rl.Vector3(300*math.sin(angle),angle*6,300*math.cos(angle))
        fr = Frustum(rl.Camera3D(eye,rl.Vector3(),rl.Vector3(0,1,0),45.+2*angle,0),16/9,1450.)
        fr.lod_fpx = 540./fr.tv
        t0=perf_counter()
        a=sorted(scene._rank(keys,near,fr,1100.))
        t1=perf_counter()
        b=sorted(table.rank(scene.sites,scene.ultra,keys,near,scene.selected,fr,1100.))
        times.append([t1-t0,perf_counter()-t1])
        assert [(k,cost) for _,_,_,k,cost,_ in a]==[(k,cost) for _,_,_,k,cost,_ in b]
        np.testing.assert_allclose([(r,n,p,c) for r,n,p,_,_,c in a],[(r,n,p,c) for r,n,p,_,_,c in b],rtol=1.e-12)
    print("Skyline median ms, original and native",np.median(times,axis=0)*1000)


def check_materials():
    # A finish code alone must not pin every part of an Ultra model.
    p=np.asarray([[0,0,0],[.01,0,0],[0,.01,0],[2,0,0],[2.01,0,0],[2,.01,0]],np.float32)
    uv=np.zeros((6,2),np.float32)
    uv[:,1]=-4096.5
    uv[3:,1]=-4097.5
    nodes,indices=geometry.build((p,uv,np.full((6,4),255,np.uint8)))
    errors=np.frombuffer(nodes,np.float32).reshape(-1,16)[:,12]
    assert len(errors)==2 and 0.<errors[0]<.02 and errors[1]>1.e30
    np.testing.assert_array_equal(np.frombuffer(indices,np.uint32),np.arange(6))


def check():
    scene = geometry.Scene()
    arrays = sphere(64)
    model = gl3d.make_model(*arrays)
    gl3d.object_detail(model,"character")
    mesh,material = model.meshes[0],model.materials[0]
    vao = mesh.vaoId
    scene.register(model,arrays)
    scene.request(vao)
    scene.request(vao)
    assert not scene.pending
    scene.begin(512)
    scene.request(vao)
    nodes,indices = scene.pending[vao].result(timeout=30)
    scene.begin(512)
    assert vao in scene.addresses and scene.resident_bytes == len(nodes)+len(indices)
    scene.forget(vao)
    assert not scene.resident_bytes and not scene.addresses
    # Retiring a VAO before publication must not attach old geometry to a reused ID.
    scene.register(model,arrays)
    scene.request(vao)
    scene.begin(512)
    scene.request(vao)
    scene.forget(vao)
    scene.begin(512)
    assert not scene.pending and not scene.live and not scene.queued
    entry = scene.upload(vao,nodes,indices,gpu=True)
    scene.begin(512)
    commands = np.empty((entry.count,5),np.uint32)
    ids = np.frombuffer(indices,np.uint32)
    target=rl.load_render_texture(512,512)
    counts=[]
    _,canonical = np.unique(arrays[0],axis=0,return_inverse=True)
    canonical=canonical.ravel()
    try:
        for d in (3.,5.,8.,12.,16.,24.,32.,48.,64.,96.,144.,220.,350.,3.):
            eye=rl.Vector3(0,0,d)
            cam=rl.Camera3D(eye,rl.Vector3(),rl.Vector3(0,1,0),60.,0)
            gl3d.weather_frame(eye,0.,0.,0.,0.,hour=12)
            matrix=rl.matrix_translate(.05,0,0)
            assert entry.count<=512
            for path in ("source","native","gpu"):
                rl.begin_texture_mode(target)
                rl.clear_background(rl.MAGENTA)
                rl.begin_mode_3d(cam)
                rl.rl_disable_backface_culling()
                entry.cpu=nodes if path=="native" else None
                if path=="source" or not scene.submit(entry,material,matrix):
                    assert path!="gpu"
                    rl.draw_mesh(mesh,material,matrix)
                rl.end_mode_3d()
                rl.end_texture_mode()
                frame=pixels(target)
                if path=="source":
                    ref=frame
                elif path=="native":
                    cpu=frame
                else:
                    np.testing.assert_array_equal(frame,cpu)
                    assert np.any(ref[:,:,:3]!=[255,0,255])
                    err=np.abs(frame.astype(float)-ref).mean()
                    assert err<1.,(d,err)
            gl("glBindBuffer",None,U,U)(INDIRECT,scene.pipeline[1])
            gl("glGetBufferSubData",None,U,Z,Z,P)(INDIRECT,0,commands.nbytes,commands.ctypes.data)
            gl("glBindBuffer",None,U,U)(INDIRECT,0)
            selected = np.concatenate([ids[start:start+n] for n,_,start,_,_ in commands if n])
            faces = canonical[selected].reshape(-1,3)
            edges = np.sort(np.concatenate([faces[:,[0,1]],faces[:,[1,2]],faces[:,[2,0]]]),axis=1)
            _,copies = np.unique(edges,axis=0,return_counts=True)
            assert np.all(copies==2),(d,np.unique(copies,return_counts=True))
            counts.append(len(faces))
            print(d,len(faces),round(err,5))
        assert counts[0]==counts[-1] and counts[-2]<counts[0]//3 and len(set(counts))>=4
        assert all(a>=b for a,b in zip(counts,counts[1:-1]))
    finally:
        scene.close()
        gl3d.free_model(model)
        rl.unload_render_texture(target)


def installed_models():
    import modelpool
    import marketart
    from test_skyline_meshes import museum_parts
    from types import SimpleNamespace
    import ultrabld

    yield "pedestrian", modelpool._job(("ped",1,0,12,0,3))[0], "character"
    yield "counter", marketart.counter(1,False), "cloth"
    if "--museum" in sys.argv:
        parts=museum_parts()
        center=(np.min([p[1] for p in parts],0)+np.max([p[2] for p in parts],0))*.5
        virtual=ultrabld._Virtual(SimpleNamespace(chunk=120))
        entries=[(*item[:4],np.asarray(item[4])-center) for item,_,_ in parts]
        yield "museum", virtual.get(virtual.add(None,[],entries)), "building"


def compare():
    from PIL import Image
    from pathlib import Path
    from time import perf_counter
    scene=geometry.Scene()
    target=rl.load_render_texture(1080,1080)
    scene.begin(1080)
    out=Path(__file__).resolve().parents[1]/"output/building_lod"
    out.mkdir(exist_ok=True,parents=True)
    for name,arrays,role in installed_models():
        t=perf_counter()
        nodes,indices=geometry.build(arrays)
        print(name,len(arrays[0])//3,"triangles",len(nodes)//64,"clusters",round((perf_counter()-t)*1000,1),"ms worker")
        model=gl3d.make_model(*arrays)
        gl3d.set_texture(model,rl.Texture(rl.rl_get_texture_id_default(),1,1,1,7))
        if role=="building":
            gl3d.apply_building_detail(model,17)
        else:
            gl3d.object_detail(model,role)
        mesh,material=model.meshes[0],model.materials[0]
        entry=scene.upload(mesh.vaoId,nodes,indices,gpu=True)
        commands=np.empty((entry.count,5),np.uint32)
        frames=[]
        x,y,z=map(float,(arrays[0].min(axis=0)+arrays[0].max(axis=0))*.5)
        matrix=rl.matrix_translate(-x,-y,-z)
        for d in ((160,400,700,1100) if role=="building" else (4,12,25,48)):
            eye=rl.Vector3(d*.6,d*.13,d*.8)
            cam=rl.Camera3D(eye,rl.Vector3(),rl.Vector3(0,1,0),60.,0)
            gl3d.weather_frame(eye,0.,0.,float(d in (12,700)),0.,hour=22 if d in (12,700) else 12)
            rl.rl_set_clip_planes(.13,32000.)
            pair=[]
            for direct in (True,False):
                rl.begin_texture_mode(target)
                rl.clear_background(rl.Color(127,156,182,255))
                rl.begin_mode_3d(cam)
                rl.rl_disable_backface_culling()
                if direct:
                    rl.draw_mesh(mesh,material,matrix)
                else:
                    assert scene.submit(entry,material,matrix)
                rl.end_mode_3d()
                rl.end_texture_mode()
                pair.append(pixels(target)[:,:,:3])
            ref,draw=pair
            mask=np.any(ref!=[127,156,182],axis=2)|np.any(draw!=[127,156,182],axis=2)
            assert mask.sum()>40
            err=np.abs(draw[mask].astype(float)-ref[mask]).mean()
            gl("glBindBuffer",None,U,U)(INDIRECT,scene.pipeline[1])
            gl("glGetBufferSubData",None,U,Z,Z,P)(INDIRECT,0,commands.nbytes,commands.ctypes.data)
            gl("glBindBuffer",None,U,U)(INDIRECT,0)
            print(name,d,"m",int(commands[:,0].sum())//3,"drawn in",np.count_nonzero(commands[:,0]),
                  "runs. RGB MAE",round(err,4),int(mask.sum()),"px")
            frames.append(np.concatenate([img[350:730,220:860] for img in pair],axis=1))
            assert err<2.,(name,d,err)
        Image.fromarray(np.concatenate(frames)).save(out/(name+"-hierarchy.png"))
        scene.forget(mesh.vaoId)
        gl3d.free_model(model)
    scene.close()
    rl.unload_render_texture(target)


if __name__=="__main__" and sys.platform=="win32":
    rl.set_trace_log_level(rl.LOG_WARNING)
    rl.set_config_flags(rl.FLAG_WINDOW_HIDDEN)
    rl.init_window(512,512,"cluster geometry")
    try:
        check_cache()
        check_shell_atlas()
        check_projection()
        check_materials()
        check()
        compare()
    finally:
        rl.close_window()
