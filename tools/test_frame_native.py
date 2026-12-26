"""Compare the compiled paths with their reference implementations on the same inputs."""
import ctypes
import os
from pathlib import Path
import random
import sys
from types import SimpleNamespace

import numpy as np
import raylib as rl

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
if sys.platform != "win32" or sys.version_info[:2] != (3,12) or sys.maxsize < 2**32:
    if __name__ == "__main__":
        sys.exit(0)
    import unittest
    raise unittest.SkipTest("Windows x64 CPython 3.12 only")
import _frame
os.environ["SK242_NATIVE"] = "0"
import actors
import trafficproc
import night
import render


def motion():
    rng = random.Random(42)
    cars = []
    for i in range(250):
        car = SimpleNamespace(uid=i, x=rng.uniform(-50,50), y=rng.uniform(-50,50),
                              h=rng.uniform(-4,4), rev=i%7==0, v=i%23, gz=2., pitch=.03, roll=.1,
                              kind=i%len(actors._RAD), rest_n=i%80, player_car=False, ctl=None, vx=0., vy=0., w=0.)
        cars.append(car)
        poses = []
        for mod in (trafficproc, _frame):
            c = SimpleNamespace(**vars(car))
            dr = {}
            mod._reckon(dr,i,c,(c.x,c.y,c.h-.02),.033,.05,c.x-i%5,c.y,c.h,.016)
            mod._settle(dr[i],c,(2.3,.01,.05),.016)
            mod._glide([c],dr,.016,.016)
            poses.append([c.x,c.y,c.h,c.gz,c.pitch,c.roll,*dr[i]])
        np.testing.assert_allclose(*poses, rtol=0, atol=1e-12)
    for subset in ([], cars[:1], cars[:80], cars):
        assert actors.body_pairs(subset) == _frame.body_pairs(subset, actors._RAD)
    for car in cars:
        car.rest_n = 60
    assert _frame.body_pairs(cars, actors._RAD) == []
    cars[-1].player_car = True
    assert actors.body_pairs(cars) == _frame.body_pairs(cars, actors._RAD)


def floats(buf):
    return memoryview(rl.ffi.buffer(buf)).cast("f")


def shadows():
    matrices = rl.ffi.new("Matrix[]", [rl.MatrixTranslate(i,0,i*.5) for i in range(64)])
    s = _frame.Shadows(floats(matrices), [(None,i,3) for i in range(64)])
    assert s.visible(0,0,10) == list(range(9))
    assert s.visible(0,0,12,(1,0,.5)) == list(range(18))
    vp = rl.ffi.new("Matrix *", rl.MatrixRotateY(.41))
    out = rl.ffi.new("Matrix[64]")
    first, count = (ctypes.c_int*64)(), (ctypes.c_int*64)()
    order = list(reversed(range(64)))
    s.fill(order,floats(vp),floats(out),first,count)
    expected = rl.ffi.new("Matrix[]", [rl.MatrixMultiply(matrices[i],vp[0]) for i in order])
    np.testing.assert_array_equal(floats(expected), floats(out))
    assert list(first)==order and list(count)==[3]*64


def beams():
    lights = night.Night.__new__(night.Night)
    lights._hero_hits = lambda x,z,dx,dz,el,*args: el
    rng = np.random.default_rng(44)
    boxes = rng.uniform(-1,1,(50,6))
    boxes[:,0] *= 30
    boxes[:,4:] = 1.
    lights._beam_occluders = lambda *args: boxes
    for ca,sa in ((1.,0.),(.8,.6)):
        night.kernels = None
        ref = lights._beam_reach(0.,0.,1.,ca,sa,40.,.45,.8,0.)
        night.kernels = _frame
        np.testing.assert_array_equal(ref, lights._beam_reach(0.,0.,1.,ca,sa,40.,.45,.8,0.))


def geometry():
    rng = np.random.default_rng(42)
    ids = rng.integers(0,1000,1024,dtype=np.uint32)
    arrays = [rng.random((1000,5),dtype=np.float32)[:,:n] for n in (3,2)]
    arrays.append(rng.integers(0,256,(1000,4),dtype=np.uint8))
    result = [np.empty((len(ids),a.shape[1]),a.dtype) for a in arrays]
    _frame.gather(ids,*arrays,*result)
    for a,b in zip(arrays,result):
        np.testing.assert_array_equal(a[ids],b)


def actor_lights():
    # Keep a reference to the original functions before installing the
    # compiled methods, as the game does on supported Windows systems.
    rigid, wheel = render._rigid_mat, render._wheel_mat
    def glows():
        lights = night.Night.__new__(night.Night)
        lights.street = 24.
        lights._cp = (0.,0.,0.)
        lights._cam_basis = (*lights._cp,0.,0.,1.,1.,0.,0.,0.,1.,0.,500.,960.,540.)
        lights._sw, lights._sh = 1920,1080
        lights._glow_q = []
        for z in (-1.,.05,1.,2.,40.,200.,500.):
            for x in (-50.,0.,1.,20.):
                lights._glow(None,x,z,.5,6.,(250,220,180),200.,0.,x==1.)
        assert lights._glow_q
        return lights._glow_q
    expected = glows()
    _frame.install_night(night)
    _frame.install_render(render)
    np.testing.assert_allclose(glows(), expected, rtol=0, atol=1e-12)
    for h in (0.,.2,-2.):
        ref = rigid(12.,3.,5.,h,.16,-.21)
        model = render._rigid_mat(12.,3.,5.,h,.16,-.21)
        for side in (-1.,1.):
            args = (h,.2,1.3,.33,side)
            np.testing.assert_array_equal(wheel(ref,*args),render._wheel_mat(model,*args))


def trees():
    import bake, treegen
    from unittest.mock import patch
    # Solid crowns are reserved for the shadow pass, even in the outer ring.
    with patch.object(treegen, "blob", side_effect=AssertionError("solid crown")), \
         patch.object(treegen, "tiers", side_effect=AssertionError("solid conifer")):
        for species in treegen.SPECIES:
            if species in ("dead", "bush"):
                continue
            for level in range(1,5):
                m = treegen.tree(species, level)
                assert m.card, (species, level)
                if level == 1:
                    assert not m.t
    for v in range(treegen.BUSH_VARIANTS):
        for level in range(1,5):
            solid, cards = treegen.tree_mesh("bush", level, v)
            # Shrubs switch from flat fronds to folded fronds with solid stems.
            assert bool(len(solid[0])) == (level >= 3)
            assert len(cards[0]) == (18, 24, 144, 384)[level-1]
            leaf = treegen.BUSH_SPECIES[v][3]
            rows_uv = np.floor(cards[1][:,1] * treegen.ATLAS_ROWS)
            assert np.all(rows_uv == treegen.LEAF_KINDS.index(leaf))
    rows = [(17.25,-43.1,3.,0,4.), (-300.,14.,1.,treegen.BUSH_KIND,-2.), (12.,27.,4.,1,2.,True)]
    old = bake.kernels
    try:
        for level in range(1,5):
            bake.kernels = None
            expected = bake.Streamer._tree_arrays(rows, level)
            bake.kernels = _frame
            actual = bake.Streamer._tree_arrays(rows, level)
            assert actual.keys() == expected.keys()
            for mat, (arrays, low, high) in expected.items():
                assert actual[mat][1:] == (low, high)
                for a, b in zip(actual[mat][0], arrays):
                    np.testing.assert_array_equal(a, b)
    finally:
        bake.kernels = old


if __name__ == "__main__":
    motion()
    shadows()
    geometry()
    beams()
    trees()
    actor_lights()
    print("PASS native motion, collisions, shadows, geometry, tree placement and headlight rays")
