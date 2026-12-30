"""Check both indirect commands and the actual rasterized result."""
import sys
from pathlib import Path
import numpy as np
import pyray as rl
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
from renderer_v2.submission import City, INDIRECT, U, P, Z, gl
from renderer_v2.grass_stream import GrassStream
from types import SimpleNamespace


def check_upload(deadline=0.):
    import gl3d
    from renderer_v2.upload import ARRAY, Upload
    rng = np.random.default_rng(42)
    streams = (rng.random((120000,3), dtype=np.float32), rng.random((120000,2), dtype=np.float32),
               rng.integers(0,256,(120000,4),dtype=np.uint8))
    if deadline is None:
        streams = tuple(a[::-1] for a in streams)
    with np.testing.assert_raises(ValueError):
        Upload((streams[0],streams[1][:-1],streams[2]))
    transfer = Upload(streams)
    assert transfer.advance(0.) is None
    transfer.cancel()
    assert transfer.model is None and not transfer.streams and transfer.transfer is None
    transfer = Upload(streams)
    from renderer_v2 import upload
    assert (transfer.transfer is not None) == upload.NATIVE_UPLOAD
    model = transfer.advance(deadline)
    slices = 1
    while model is None and slices < 10:
        model = transfer.advance(deadline)
        slices += 1
    assert slices == (6 if deadline == 0. else 1) and model.meshes[0].triangleCount == 40000
    for i, original in zip((0,1,3), streams):
        data = np.empty_like(original)
        gl("glBindBuffer",None,U,U)(ARRAY,model.meshes[0].vboId[i])
        gl("glGetBufferSubData",None,U,Z,Z,P)(ARRAY,0,data.nbytes,data.ctypes.data)
        np.testing.assert_array_equal(original,data)
    gl("glBindBuffer",None,U,U)(ARRAY,0)
    gl3d.free_model(model)


def check():
    from unittest.mock import patch
    from renderer_v2 import upload
    for native in (False,True):
        if native and (sys.platform!="win32" or upload.kernels is None):
            continue
        with patch.object(upload,"NATIVE_UPLOAD",native):
            check_upload()
            check_upload(None)
    pos = np.array([[-.9,-.9,0],[.9,-.9,0],[0,.9,0]])
    a = City({i:(pos+[3*i,0,0],np.zeros((3,2)),np.full((3,4),255)) for i in range(2)})
    rt = rl.load_render_texture(100,100)
    # A shadow draw with different ranges must invalidate the cached city upload.
    for keys in ((0,1), (0,1), [1], (0,1), (1,)):
        rl.begin_texture_mode(rt)
        rl.clear_background(rl.BLACK)
        rl.rl_set_matrix_projection(rl.matrix_identity())
        rl.rl_set_matrix_modelview(rl.matrix_identity())
        a.draw(keys,a.model.materials[0])
        rl.end_texture_mode()
        commands = np.empty((len(keys),4),np.uint32)
        a.bind(INDIRECT,a.output)
        gl("glGetBufferSubData",None,U,Z,Z,P)(INDIRECT,0,commands.nbytes,commands.ctypes.data)
        a.bind(INDIRECT,0)
        img = rl.load_image_from_texture(rt.texture)
        red = rl.get_image_color(img,50,50).r
        rl.unload_image(img)
        print(commands,red)
        assert red == (255 if 0 in keys else 0)
        assert list(commands[:,0]) == [3 if k==0 else 0 for k in keys]
    from renderer_v2.forest import Forest,pack
    import farview, gl3d, treegen
    world = SimpleNamespace(th_v=lambda x,z:np.zeros_like(x),ground_y=lambda x,z:0.)
    sites = np.array([[0,0,2,0],[1,1,2,0],[4,2,2,0]])
    data = pack(world,sites,{(0,0):[0,1],(1,0):[2]},3)
    for site, instance in zip(sites, data[0]):
        sp, v, yaw, scale, _ = treegen.pick(*site)
        pos, uv, _ = treegen.tree_mesh(sp, 1, v)[1]
        np.testing.assert_allclose(instance[3:5], pos.max(axis=0)[:2]*scale)
        np.testing.assert_allclose(instance[5:7], uv[5])
        np.testing.assert_allclose(instance[8], yaw)
    far = farview.FarView(world)
    trees = Forest(data,farview.FS,gl3d.tree_pack()[1])
    rl.rl_set_matrix_projection(rl.matrix_ortho(-10,10,-10,10,-10,10))
    for k,expected in [((1,0),[12,1,0,2]),(("T",0,0),[12,3,0,0])]:
        trees.draw([k],trees.model.materials[0])
        trees.bind(INDIRECT,trees.output)
        gl("glGetBufferSubData",None,U,Z,Z,P)(INDIRECT,0,16,commands.ctypes.data)
        trees.bind(INDIRECT,0)
        np.testing.assert_array_equal(commands[0],expected)
    trees.close()
    far.close()
    a.close()
    stream = GrassStream(100)
    entry = [rt]
    st = SimpleNamespace(ground={0:entry},detail=1,world=SimpleNamespace(chunk=100,margin=0))
    stream.request(0,entry,1)
    import time
    for _ in range(1000):
        if stream.poll(st):
            break
        time.sleep(.001)
    else:
        raise AssertionError("readback stalled")
    stream.close()
    assert gl("glGetError",U)()==0
    rl.unload_render_texture(rt)
    print("PASS indirect submission and asynchronous readback")


if __name__=="__main__":
    rl.set_config_flags(rl.FLAG_WINDOW_HIDDEN)
    rl.init_window(100,100,"city")
    try:
        check()
    finally:
        rl.close_window()
