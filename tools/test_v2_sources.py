"""Check source positions, camera occlusion, and solar transitions."""
import math
import os
from pathlib import Path
import sys
from types import SimpleNamespace

import numpy as np
import pyray as rl

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
os.environ["SK242_RENDERER"] = "v2"
import cockpit
import gl3d
import night
import sunshadow
from clock import GameClock
from render import _rigid_mat
from world import World


def check_stream_wait():
    # A walker exactly on the axis of a narrow one-way segment has no
    # lateral direction. This used to crash the pedestrian worker at GTC.
    world = World.__new__(World)
    world._oneway_grid = {(0,0): [(0.,0.,12.,0.,2.)]}
    assert not world._between_carriageways(6.,0.)
    from bake import Streamer
    from renderer_v2.streaming import prioritize
    order = [(0,0),(0,1),(-1,0),(1,0)]
    fronts = {(1,0):[(1,0,150,20)], (-1,0):[(-2,-5,2,5)]}
    assert prioritize(order,fronts,1.,2.) == [(-1,0),(1,0),(0,0),(0,1)]
    assert prioritize(order,fronts,0.,80.) == order
    key = (1,2)
    st = Streamer.__new__(Streamer)
    st.world = SimpleNamespace(chunk=120, chunks={key: {"m": {17:(0,3)}}})
    st.focus = (180, 300)
    assert st._tree_want(key, False) == 4
    st.eye_height = 85.
    assert st._tree_want(key, False) == 3
    st.building_stream = SimpleNamespace(scale=1.5)
    assert st._tree_want(key, False) == 4
    st.building_stream = None
    st.eye_height = 15.
    assert st._tree_want(key, False) == 4
    st._part, st.meshes = {}, {}
    st.terrain = None
    # A previous frame started a read. No deadline on this call must
    # not allow it to consume the material before the worker is done.
    st._prep = {key: {17: SimpleNamespace(done=lambda: False)}}
    assert not st._load_meshes(key, deadline=None)
    assert st._part[key][1] == [(17,(0,3))]


def check_junction_lights():
    import junctiongate
    edge = dict(drive=True,a=1,b=2,pts=[(-.5,0.),(64.,0.)])
    sim = SimpleNamespace(w=SimpleNamespace(edges=[edge]),
                          traffic=SimpleNamespace(junctions={1:5.,2:5.}),
                          lights=SimpleNamespace(nodes={1:((1.,0.),()),2:((84.,0.),())}))
    grid = junctiongate._index(sim)
    assert grid[-1,0][0][3] and not grid[2,0][0][3]
    assert junctiongate._index(sim) is grid


def check_capture_spans():
    from ultrabld import _Virtual
    rng = np.random.default_rng(42)
    pos = rng.random((12,3), dtype=np.float32)
    uv = rng.random((12,2), dtype=np.float32)
    col = rng.integers(0,256,(12,4),dtype=np.uint8)
    source = (pos,uv,col)
    pages = _Virtual(SimpleNamespace(mesh_arrays=lambda *_: source))
    pages.maps["tower"] = np.frombuffer(b"".join(a.tobytes() for a in source),np.uint8)
    off = pages.add((0,12), [(3,6)], [("bin","tower",0,12,(1.,2.,3.)), ("mem",source)])
    spans = [(0,6), (6,6), (12,12), (24,12)]
    original = pos.copy()
    got = [pages.capture(off,start,n) for start,n in spans]
    assert not pages.lru
    spans.append((12,24))
    got.append(pages.capture(off,12,24))
    np.testing.assert_array_equal(pos,original)
    loaded = pages.get(off)
    np.testing.assert_array_equal(loaded[0][3:9],0.)
    np.testing.assert_array_equal(loaded[0][12:24],original+np.array((1.,2.,3.),np.float32))
    np.testing.assert_array_equal(loaded[1],np.tile(uv,(3,1)))
    np.testing.assert_array_equal(loaded[2],np.tile(col,(3,1)))
    for (start,n), result in zip(spans,got):
        for a,b in zip(result,pages.get(off)):
            np.testing.assert_array_equal(a,b[start:start+n])


def check_hidden_props():
    w = World.__new__(World)
    w.broken = [(-1.,2.,.5,4.,"pole"), (1.,2.,.5,4.,"pole")]
    w._hidden_cells = {(-1,0): w.broken[:1], (0,0): w.broken[1:]}, 2
    w.broken.extend([(4.,2.,.5,4.,"pole"), (6.,2.,.5,4.,"tree")])
    w.broken_extra = [(8.,2.,.5,0.,4.,10.,2.)]
    triangles = np.full((4097,3,3), 30., np.float32)
    for i,x in zip((0,255,256,512,4096),(-1,1,4,6,9)):
        triangles[i] = (x,1,2)
    triangles[257] = (4,1,2)
    triangles[257,2,1] = 5
    expected = triangles.copy()
    expected[[0,255,256,4096]] = 0
    out = w.hide_broken(triangles.reshape(-1,3), (0,0,120,120))
    np.testing.assert_array_equal(out.reshape(triangles.shape), expected)
    assert triangles[0,0,0] == -1


def check_lights():
    lights = night.Night.__new__(night.Night)
    lights.lamp_height = {}
    lights.w = SimpleNamespace(th=lambda *_: 3.)
    assert lights._bulb_height(2,7,None)==9.5
    assert lights._bulb_height(2,7,10.)==16.5
    lights._spot_new = []
    lights._vel = (0.,0.)
    lights._LAMP_GEOM = {0:(2.,.7,.8,-2.,.6,.8,False,False,False)}
    lights._beam_reach = lambda *_: (1.,)*32
    body = SimpleNamespace(x=10.,y=3.,az=2.,kind=0,pitch=.02,roll=.01,h=.7,
                           susp=SimpleNamespace(z=.03,p=.06,r=.09))
    sim = SimpleNamespace(mode="car",car=body)
    lights._lights(None,10.,3.,.7,0,1.,1.,False,base_gy=2.,hero_body=body,
                   hero_sim=sim,skip_glows=True)
    lights._spot_flush((10.,3.),.016)
    body.susp.z = -.02
    body.h = .8
    lights._align_beams(sim)
    st = gl3d._lamp_state
    assert st["ns"]==2 and len(st["sr"])==64
    pose = _rigid_mat(10.,1.98,3.,.8,.08,.10)
    for i,side in enumerate((-1,1)):
        p = rl.vector3_transform(rl.Vector3(2.,.7,side*.8),pose)
        np.testing.assert_allclose(st["sa"][4*i:4*i+3],(p.x,p.y,p.z),atol=1.e-5)
        np.testing.assert_allclose(st["slopes"][i],math.tan(.08))
    assert st["sa"][1]>st["sa"][5]


def check_street_lamps():
    import lampgrid
    lights = night.Night.__new__(night.Night)
    lights.cells = {(0,0): [(1.,2.,None),(10.,2.,None),(20.,2.,10.)]}
    lights.w = SimpleNamespace(th=lambda *_: 3., ground_y=lambda *_: 3.2, broken=[])
    lights.lamp_height, lights.doors = {}, []
    lights._lamp_r = lambda *_: 31.
    lights._prepare_lamps()
    clock = GameClock(sunshadow.SUNSET)
    clock.shift(-sunshadow.street_minutes(clock.hour,clock.day)/60 + 1/60)
    assert lights._street_update(clock)
    gains = lights._levels.copy()
    assert np.all((gains>0)&(gains<1)) and len(set(gains))==3
    clock.shift(1/60)
    lights._street_update(clock)
    assert np.all(lights._levels>gains)
    clock.shift(6/60)
    lights._street_update(clock)
    assert np.all(lights._levels==1.)
    lights.w.broken.append((1.,2.,.7,10.,"post",73,0.,1.))
    flicker = []
    for i in range(40):
        clock.minutes = i*.11
        lights._street_update(clock)
        flicker.append(lights._levels[0])
    assert min(flicker)==0. and max(flicker)>.5 and np.all(lights._levels[1:]==1.)
    pos,reach,weights = lights._lg_arr
    np.testing.assert_allclose(pos,[(.9,3.36,5.8),(10.,9.5,2.),(20.,16.5,2.)])
    _,data,_,ids = lampgrid.build(pos,reach,0,0,weights,indices=True)
    lights._lg_data = data,np.arange(3),ids
    lights._grid_levels()
    np.testing.assert_allclose(data[0,:3,:3],pos)
    assert abs((-data[0,0,3]%1)*2-flicker[-1])<.001
    assert list(data[0,1:3,3])==[31.,38.]


def check_sun():
    # A thin building between the old 42 and 56 metre visibility samples.
    ring = [(48.,-1.),(48.5,-1.),(48.5,1.),(48.,1.)]
    world = SimpleNamespace(pg2={(6,0):[(1,ring,12.)]},_in_ring=World._in_ring)
    eye = rl.Vector3(0.,2.,0.)
    assert cockpit._sun_wall(world,eye,1.,.1,0.)
    assert not cockpit._sun_wall(world,eye,1.,.4,0.)
    assert not cockpit._sun_wall(world,eye,-1.,.1,0.)
    assert not cockpit._sun_wall(world,eye,0.,.1,1.)
    def strength(hour):
        return sunshadow.strength_at(hour,GameClock(hour).dark)
    assert strength(5.75)==strength(20.25)==0.
    assert 0.<strength(6.)<strength(6.25)<strength(6.5)<strength(7.)==.92
    assert strength(6.5)>.8
    for hour in (6.,6.25,6.5,7.,8.,9.):
        np.testing.assert_allclose(strength(hour),strength(26.-hour))
        np.testing.assert_allclose(sunshadow.sun_color(hour),sunshadow.sun_color(26.-hour))
    # The old 08:00/18:00 golden tint now occurs 30 min closer to sunrise/sunset.
    for hour, previous in ((7.5,8.), (8.,8.5), (18.,17.5), (18.5,18.)):
        e = sunshadow.sun_at(hour)[1]
        np.testing.assert_allclose(sunshadow.daylight_elevation(e),sunshadow.sun_at(previous)[1])
    for h in (5.,6.,13.,20.,21.):
        e = sunshadow.sun_at(h)[1]
        assert sunshadow.daylight_elevation(e) == e
    assert sunshadow.sun_color(7.5)[2]<.35<sunshadow.sun_color(8.)[2]
    assert GameClock(7.).dark == GameClock(18.).dark == 0.
    assert GameClock(6.75).dark > 0 and GameClock(18.25).dark > 0
    assert sunshadow.sun_color(13.)==(1.,.99,.96)
    elevations = np.linspace(-20.,66.,1000)
    palette = [sunshadow.color_elevation(math.radians(d)) for d in elevations]
    assert np.all(np.diff(palette)>0)
    for degrees in (-14,-8,-4,0,6,16,35):
        stop = np.interp(math.radians(1.4*degrees),palette,elevations)
        a,b = [sunshadow.sky_palette(math.radians(stop+d)) for d in (-.001,.001)]
        np.testing.assert_allclose(np.hstack(a),np.hstack(b),atol=1.e-5)


if __name__=="__main__":
    check_stream_wait()
    check_junction_lights()
    check_capture_spans()
    check_hidden_props()
    check_lights()
    check_street_lamps()
    check_sun()
    print("PASS street, bridge, suspension, thin-wall occlusion and solar transitions")
