"""Run with the installed world. --graphics additionally exercises the Raylib scene draws."""
from pathlib import Path
from collections import defaultdict
import math
import random
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
import actors
import crews
import neighbourhood as n
import neighbourart
import vehicles
import world


def check():
    w = world.World("data/cache/world")
    sim = actors.Sim(w,random.Random(13),0,0)
    sim.crews = crews.Crews(sim)
    sim.crews.enabled = lambda: False
    sim.pajak.wait = 9999
    found = {kind:[] for kind in n.LENGTH}
    for ei,e in enumerate(w.edges[:2400]):
        if e["len"]<42:
            continue
        for kind in found:
            loc = n.site(sim,kind,ei,1,e["len"]/2)
            if loc:
                found[kind].append(loc)
    print("Locations", {k:len(v) for k,v in found.items()},flush=True)
    assert all(found.values())
    # Exercise selection from nearby cells as well as deterministic placement.
    for kind in found:
        fx,fy = found[kind][0][0][:2]
        life = n.Neighbourhood()
        life.rng.seed(97)
        life.queue = [kind]
        sim.car.x,sim.car.y = fx+50,fy
        for i in range(50):
            life.find(sim,fx+50,fy)
            if life.scene:
                break
        assert life.scene,kind
        print("acquired",kind,i+1,flush=True)
        life.scene.end()
    graphics = "--graphics" in sys.argv
    if graphics:
        import pyray as rl
        rl.set_trace_log_level(rl.LOG_WARNING)
        rl.set_config_flags(rl.FLAG_WINDOW_HIDDEN)
        rl.init_window(860,510,"Neighbourhood test")
        v = rl.Vector3
    for kind,sites in found.items():
        seen = set()
        for trial in range(6):
            loc = sites[trial%len(sites)]
            sim.car.x,sim.car.y = loc[0][0]+24,loc[0][1]
            sim.car.az = w.ground_y(sim.car.x,sim.car.y)
            sim.traffic.cars.clear()
            event = n.Scene(sim,kind,loc,random.Random(trial))
            sim.car.honk_t = 1.15
            sim.mode = "car"
            sim.car.x = loc[0][0]+20
            event.interact()
            assert event.horn_at > 0
            sim.car.honk_t = 0
            home = n.wall(w,loc[0],32)
            up = n.Balcony(sim,home,event.rng) if home else None
            if up:
                assert home[0][2]+3 < up.base[2] < home[2]-2
            assert not n.site(sim,kind,event.ei,1,event.s)
            messages = []
            upstairs = False
            for i in range(1600):
                if event.update(1/30):
                    break
                if up:
                    up.update(1/30,event)
                    upstairs |= any(a=="shout" and d.get("height",0)>5 for a,d in sim.events)
                    peds = []
                    up.actors(peds)
                    assert all(p[1]==up.base[2] for p in peds)
                messages.extend(a for a,d in sim.events)
                sim.events.clear()
                if kind=="move":
                    seen.add(event.furniture)
                    assert not actors._bld_top(w,*event.load[:2])
                if kind=="water":
                    seen.add(round(event.pressure,1))
                for b,_ in event.fleet:
                    for side in (-1,1):
                        for end in (-1,1):
                            corner = n.offset((b.x,b.y,b.az),b.h,end*vehicles.HALF_L[b.kind],side*vehicles.HALF_W[b.kind])
                            assert w._asphalt(*corner[:2])
                if graphics and i%15==0 and trial<3:
                    rl.begin_drawing()
                    rl.clear_background(rl.SKYBLUE)
                    x,y,h = event.start
                    rl.begin_mode_3d(rl.Camera3D(v(x+6,h+7,y-9),v(x,h+1,y),v(0,1,0),52,0))
                    neighbourart.draw_scene(rl,event,{})
                    if up:
                        neighbourart.balcony(rl,up,{})
                    rl.end_mode_3d()
                    rl.end_drawing()
            else:
                raise AssertionError("scene did not leave")
            if up:
                assert upstairs
            assert messages.count("shout")>=6, messages
            assert not sim.crews.cone_bodies
            assert all(p not in sim.peds.list for p in event.team)
            assert all(b not in sim.bodies for b,_ in event.fleet)
            assert len(sim.traffic.cars)==len(event.fleet)
            if kind=="wedding":
                assert event.distance>=12 and messages.count("horn")>=3
        if kind=="water":
            assert max(seen)>1 and min(seen)==0
        if kind=="move":
            assert len(seen)==2
        print(kind,"OK",flush=True)
    if graphics:
        rl.close_window()
    sim.traffic.cars.clear()
    loc = found["water"][0]
    event = n.Scene(sim,"water",loc,random.Random(0))
    event.team[0].mode = "air"
    assert event.update(.1)
    assert not sim.crews.cone_bodies
    sim.peds.list.remove(event.team[0])
    # Drive real city simulation including the traffic handoff.
    inp = defaultdict(int,throttle=0.,steer=0.,handbrake=True,attack=False,move=(0,0))
    for kind in found:
        loc=found[kind][0]
        sim.car.x,sim.car.y=loc[0][0]+28,loc[0][1]
        sim.car.az=w.ground_y(sim.car.x,sim.car.y)
        sim.traffic.cars.clear()
        life=sim.neighbourhood=n.Neighbourhood()
        event=life.scene=n.Scene(sim,kind,loc,random.Random(7))
        for i in range(1400):
            sim.update(.04,inp,2)
            sim.events.clear()
            if life.scene is None:
                break
        assert event.ready and event.t>=n.LENGTH[kind],(kind,event.t)
        for i in range(12):
            sim.update(.04,inp,2)
        print("Sim.update",kind,"OK",flush=True)


if __name__=="__main__":
    check()
