"""Offline city visibility replay. Record with SK242_RECORD_CITY=1 in V2."""
from pathlib import Path
import sys
import hashlib
import pyray as rl
import numpy as np
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"src"))
from renderer_v2.submission import City, INDIRECT, U, P, Z, gl


def verify(city, ids, matrix):
    # Compare every fixed command to a double precision support-plane oracle.
    rl_vp = rl.Matrix(*matrix.reshape(4,4).T.ravel().tolist())
    city.submit(ids, rl_vp, city.model.materials[0])
    commands = np.empty((len(ids),4),np.uint32)
    city.bind(INDIRECT,city.output)
    gl("glGetBufferSubData",None,U,Z,Z,P)(INDIRECT,0,commands.nbytes,commands.ctypes.data)
    city.bind(INDIRECT,0)
    boxes = city.bounds[ids].astype(float)
    vp = matrix.reshape(4,4).T.astype(float)
    planes = np.concatenate((vp[3]+vp[:3],vp[3]-vp[:3]))
    lo = boxes[:,:3]-.05
    hi = boxes[:,4:7]+.05
    support = hi@np.maximum(planes[:,:3],0).T+lo@np.minimum(planes[:,:3],0).T+planes[:,3]
    visible = np.all(support>=0,axis=1)
    np.testing.assert_array_equal(commands[:,0],np.where(visible,boxes[:,7],0))
    np.testing.assert_array_equal(commands[:,2],boxes[:,3])
    assert (commands[:,1]==1).all() and (commands[:,3]==0).all()
    return len(ids),int(visible.sum())


def replay(folder):
    with np.load(folder/"arena.npz",allow_pickle=False) as arena, np.load(folder/"views.npz",allow_pickle=False) as views:
        bounds = arena["bounds"]
        assert arena["schema"]==views["schema"]==1
        streams = [arena[k] for k in ("position","uv","color")]
        content = hashlib.sha256(bounds)
        for a in streams:
            content.update(a)
        assert arena["digest"]==views["digest"]==content.hexdigest()
        arrays = {i:tuple(a[int(b[3]):int(b[3]+b[7])] for a in streams) for i,b in enumerate(bounds)}
        city = City(arrays)
        try:
            np.testing.assert_array_equal(city.bounds,bounds)
            indices = np.split(views["indices"],views["ends"][:-1])
            assert len(indices)==len(views["matrices"])
            total = np.sum([verify(city,ids,vp) for ids,vp in zip(indices,views["matrices"])],axis=0)
            print("PASS",len(indices),"views,",total[0],"ranges,",total[1],"visible")
        finally:
            city.close()


if __name__=="__main__":
    import os
    os.environ["SK242_RECORD_CITY"]="0"
    rl.set_config_flags(rl.FLAG_WINDOW_HIDDEN)
    rl.init_window(100,100,"city replay")
    try:
        replay(ROOT/"output/v2/replay")
    finally:
        rl.close_window()
