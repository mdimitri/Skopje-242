"""Solo city integration and rig tests. --graphics uses a hidden Raylib context."""
from pathlib import Path
import math
import random
import sys
from types import SimpleNamespace
from collections import defaultdict

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
import actors
import characterart
import civicmoves
import crews
import maalo as m
import maalo_cats
import night
import world


def fixtures(w,sim):
    spots = {}
    for ei in range(min(6500,len(w.edges))):
        e = w.edges[ei]
        if e["len"]<40:
            continue
        loc = m.site(sim,"tree",ei,1,e["len"]/2)
        if loc:
            for k in m.DURATION:
                if k not in spots and k!="fish" and (q:=m.pitch(sim,k,loc)):
                    spots[k] = (q,loc)
        if len(spots)==len(m.DURATION)-1:
            break
    for x in range(-800,800,7):
        for y in range(-800,800,7):
            if w.surface(x,y)==1:
                for i in range(8):
                    if q:=m.bank(w,x,y,i*math.pi/4):
                        spots["fish"] = (q,None)
                        return spots
    raise AssertionError("no open riverbank")


def test_contacts():
    g = m.Grapevine()
    for key in m.STORIES:
        g.witness(key,0)
        for i in range(3):
            assert m.STORIES[key][i] in g.pass_on(i,i+1)
    h = m.Grapevine()
    h.load(g.save())
    assert h.save()==g.save()
    h.load([None,[],["a",[],{},0,2]])
    assert not h.knows


def test_lamps(w,sim):
    n = night.Night(w)
    x,y = w.lamps[0][:2]
    c = SimpleNamespace(hour=23.,day=2,minutes=1380)
    n._street_update(c)
    assert n.shadow_strength(x,y)>0
    w.maalo_outage = x,y,12
    n._street_update(c)
    assert n.shadow_strength(x,y)==0
    w.maalo_outage = None
    n._street_update(c)
    assert n.shadow_strength(x,y)>0


def chains(sim,spots):
    life = m.Life()
    life.rng.seed(33)
    spot,loc = spots["tree"]
    sim.car.x,sim.car.y = spot[0][0]+24,spot[0][1]
    a = m.Act(life,sim,"tree",spot,loc)
    a.t = 23.98
    a.update(.1)
    assert life.debris
    a.end()
    life.leaves = spot[0]
    drain = life.choose(sim,*spot[0][:2])
    assert drain.kind=="drain"
    sim.car.x,sim.car.y = drain.target[:2]
    sim.car.vx = 14
    sim.peds.raining = True
    depth = drain.depth
    drain.update(.04)
    assert drain.splashes and drain.depth<depth
    sim.car.vx = 0
    sim.peds.raining = False
    drain.end()
    spot,loc = spots["power"]
    sim.car.x,sim.car.y = spot[0][0]+24,spot[0][1]
    a = m.Act(life,sim,"power",spot,loc)
    a.update(.1)
    assert sim.w.maalo_outage
    a.team[0].mode = "air"
    assert a.update(.04) and not sim.w.maalo_outage and not sim.crews.cone_bodies
    sim.peds.list.clear()
    a = m.Act(life,sim,"inspector",*spots["inspector"])
    a.t = 12.
    x,_,z = a.display_crate(3)
    q = a.at(x,z)
    p = SimpleNamespace(x=q[0],y=q[1],az=q[2],push_out=lambda w:None)
    a.avoid(p)
    assert m.near(p,q)>.4
    a.end()
    # Test the leap, sleep, startle and return without a live driver.
    x,y,z = q
    b = actors.Body(x,y,0,0,0)
    sim.bodies.append(b)
    cat = maalo_cats.Cat((x+1.2,y+1.4,z),life.rng)
    cat.state,cat.car,cat.wait = "approach",b,0
    for i in range(20):
        cat.step(life,sim,.04)
    assert cat.state=="nap"
    b.vx = 1.
    for i in range(20):
        cat.step(life,sim,.04)
    assert cat.state=="wash" and abs(cat.gz-z)<.001
    sim.bodies.remove(b)
    sim.car.x,sim.car.y = spot[0][0]+60,spot[0][1]
    life.pending = ["board"]
    life.last = ["fish"]
    for i in range(120):
        chosen = life.choose(sim,sim.car.x,sim.car.y)
        if chosen:
            break
    assert chosen and chosen.kind=="board"
    chosen.end()
    print("automatic discovery",i+1,flush=True)
    print("chains and interruption OK",flush=True)


def main():
    test_contacts()
    graphics = "--graphics" in sys.argv
    if graphics:
        import pyray as rl
        rl.set_trace_log_level(rl.LOG_WARNING)
        rl.set_config_flags(rl.FLAG_WINDOW_HIDDEN)
        rl.init_window(700,400,"Maalo")
        V = rl.Vector3
    w = world.World("data/cache/world")
    sim = actors.Sim(w,random.Random(13),0,0)
    sim.crews = crews.Crews(sim)
    sim.crews.enabled = lambda:False
    sim.pajak.wait = 9999
    sim.reactions.world = w
    life = sim.neighbourhood.life
    life.rng.seed(24)
    fixtures_by_kind = fixtures(w,sim)
    print("sites",list(fixtures_by_kind),flush=True)
    assert set(fixtures_by_kind)==set(m.DURATION)
    test_lamps(w,sim)
    print("lamps OK",flush=True)
    chains(sim,fixtures_by_kind)
    clips,seen,boards = set(),set(),set()
    for k,(spot,loc) in fixtures_by_kind.items():
        for trial in range(5):
            sim.peds.list.clear()
            sim.traffic.cars.clear()
            sim.car.x,sim.car.y = spot[0][0]+24,spot[0][1]
            a = life.active = m.Act(life,sim,k,spot,loc)
            cat = maalo_cats.Cat(a.at(-2,1),life.rng)
            life.cats = [cat]
            if k=="board":
                boards.add(a.table)
            if k=="fish":
                seen.add(a.cast)
            for i in range(1200):
                if a.update(.05):
                    break
                cat.step(life,sim,.05)
                sim.events.clear()
                if i%43==0 and graphics and trial==0:
                    rl.begin_drawing()
                    rl.clear_background(rl.SKYBLUE)
                    x,z,y = a.start
                    rl.begin_mode_3d(rl.Camera3D(V(x-4,y+4,z-6),V(x,y+1,z),V(0,1,0),45,0))
                    life.draw(rl,{})
                    rl.end_mode_3d()
                    rl.end_drawing()
                for p in a.team:
                    assert math.isfinite(p.gz) and abs(p.gz-w.ground_y(p.x,p.y))<.01
                    if p.pose and p.pose not in clips:
                        clips.add(p.pose)
                        for phase in (0.,.48,1.):
                            mesh,grips = characterart.mesh(p.arch,p.shirt,civicmoves.frame(p.pose,phase),p.skin,3)
                            assert len(grips)>=2
            assert a.ready and a.t>=a.duration,(k,a.t)
            assert not sim.crews.cone_bodies
            assert all(b not in sim.bodies for b,_ in a.fleet)
            assert len(sim.traffic.cars)==len(a.fleet)
            if k=="melon":
                assert len(a.fruit)>=3 and any(f[-1] for f in a.fruit)
            if k=="power":
                assert w.maalo_outage is None
            if k=="drain":
                assert not a.depth
        print(k,"OK",flush=True)
    assert len(boards)==2 and len(seen)>=2
    print("clips",sorted(clips),flush=True)
    life.active = None
    sim.peds.list.clear()
    sim.traffic.cars.clear()
    for st in w.bus_stops:
        b = SimpleNamespace(x=st[0],y=st[1],h=0.)
        bus = SimpleNamespace(body=b,wait=8.,line=SimpleNamespace(ref="5"))
        sim.car.x,sim.car.y = st[:2]
        sim.transit = SimpleNamespace(buses=[bus],stops=[st],door=lambda _:st[:2],movers=[])
        life.bus_arrival(sim,bus,0)
        if life.runner:
            break
    assert life.runner
    for step in range(160):
        if life.runner.update(.05):
            break
    assert sim.transit.movers and sim.transit.movers[0].mode=="board"
    miss = m.Act(life,sim,"bus",(life.runner.start,life.runner.h,None),bus=(6.,4.,bus))
    bus.wait = 0.
    for i in range(150):
        miss.update(.05)
    assert miss.team[0].mode=="svc" and len(sim.transit.movers)==1
    miss.end()
    life.runner = None
    sim.transit = None
    print("boarding OK",flush=True)
    for k in fixtures_by_kind:
        spot,loc = fixtures_by_kind[k]
        sim.peds.list.clear()
        sim.traffic.cars.clear()
        sim.car.x,sim.car.y = spot[0][0]+24,spot[0][1]
        sim.car.az = w.ground_y(sim.car.x,sim.car.y)
        sim.neighbourhood.wait = 999
        a = life.active = m.Act(life,sim,k,spot,loc)
        inp = defaultdict(int,throttle=0.,steer=0.,handbrake=True,attack=False,move=(0,0))
        for i in range(1400):
            sim.update(.04,inp,2)
            sim.events.clear()
            if life.active is None:
                break
        assert a.ready and a.t>=a.duration,(k,a.t)
        print("Sim.update",k,"OK",flush=True)
    if graphics:
        rl.close_window()


if __name__=="__main__":
    main()
