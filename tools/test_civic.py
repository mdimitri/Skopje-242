"""Solo city service regression checks. Optional --city reads the installed world."""
from pathlib import Path
import math
import random
import sys
from types import SimpleNamespace as NS

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
import actors
import characterart
import civicmoves
import crews
import garbage
import gl3d
import pajak
import pajakrig
import rescueart
import services
import streetmess
import vehicles
from test_traffic_recovery import setup, road, car


def sites():
    import world
    w = world.World("data/cache/world", navigation=False)
    sim = NS(w=w,traffic=NS(cars=[],internal_links=set()),bodies=[],peds=NS(list=[]))
    g = crews.Crews(sim)
    n = m = k = 0
    for ei in g._candidates()[:1800]:
        e = w.edges[ei]
        if g._stretch(ei,1):
            k += 1
        for d in ((1,) if e['ow'] else (1,-1)):
            x,y,a,b = w.edge_point(e,e['len']/2)
            l = actors.Traffic.lanes_of(e,d)[-1]
            c = NS(x=x-b*l*d,y=y+a*l*d,h=math.atan2(b*d,a*d),v=6,stuck=0,rev=0,kind=1)
            site = pajak.park_site(sim,c)
            if site and any(pajak.walkable(w,site[0],c.h,u) for u in (-1,1)):
                n += 1
                pos = pajak.berth(sim,site[0],c.h,())
                if pos:
                    m += 1
                    if m<5:
                        print(ei,d,site,pos)
    print('paint',k,'sites',n,'berths',m)
    assert min(n,m,k) > 0


def scene():
    tr = setup(road(0,1,(0.,0.),(200.,0.),width=14.))
    w = tr.w
    w.points_near = lambda *a: ()
    w._asphalt = lambda x,y: abs(y)<7.
    w.pedestrian_ground = lambda x,y: abs(y)>=7.
    w.ground_y = lambda x,y: .15 if abs(y)>=7. else 0.
    log = []
    sim = NS(w=w,traffic=tr,bodies=[],peds=NS(list=[]),mp_view=None,rng=random.Random(3),
             focus=lambda:(45.,5.,0.,0.),ev=lambda *a,**kw:log.append((a,kw)),log=log)
    sim.services = services.Services(sim)
    return sim


def towing():
    for seed in range(6):
        sim = scene()
        c = car(sim.traffic,85,5.25,speed=6)
        c.gz = 0.
        site = pajak.park_site(sim,c)
        assert site
        assert site[1] < 0
        job = pajak.Incident(sim,random.Random(seed),c,*site)
        assert c not in sim.traffic.cars
        sv = sim.services
        def spawn(j,k,x,y):
            j.body = actors.Body(x-2,y,0,k,0)
            j.body.az = 0.
            sim.bodies.append(j.body)
            return True
        sv._spawn_vehicle = spawn
        sv._nodes = {0:(300.,0.)}
        sv._graph = lambda: None
        sv.route = lambda *a: [(0,0,10),(300,0,10)]
        sv._ctl = lambda *a: False
        stages = set()
        for i in range(3000):
            stages.add(job.stage)
            if job.step(1/30) or 'depart' in stages:
                break
        assert 'depart' in stages, stages
        assert job.car not in sim.bodies
        assert {'run','offer','no','lost','up','down'} <= job.said, job.said
        assert abs(job.car.az-pajakrig.DECK)<.001
        truck = job.dispatch.body
        truck.pitch, truck.roll, truck.az = .08, -.04, -8.7
        assert math.isclose(math.dist(pajakrig.origin(truck), pajakrig.cargo(job.spot, truck, 45)),
                            math.hypot(1.12, pajakrig.DECK))
        job.finish()
    print('towing OK')


def painting():
    for d in (-1,1):
        sim = scene()
        cv = crews.Crews(sim).start(0,d)
        assert cv
        assert all(abs(wk[4]-cv.lane)<cv.half_lane for wk in cv.workers)
        for k in range(200):
            cv.sp = 40+k*.1
            jets = list(cv.nozzles())
            assert jets
            for px,pz,x,z,width,on in jets:
                assert abs(pz*d-cv.lane) <= cv.half_lane
                assert abs(z*d-cv.lane) <= cv.half_lane+.015
                assert math.dist((px,pz),(x,z))<.2
        hands = set()
        for i in range(600):
            cv._drive = lambda *a: None
            cv.update(1/30)
            for p, role, *_ in cv.workers:
                if getattr(p, "carry_cone", False):
                    hands.add(role)
                if p.pose == "flag":
                    hands.add("flag")
        assert hands == {"pick","place","flag"}, hands
    print('paint OK')


def mesh():
    truck = gl3d.car_arrays(pajak.TOW, 0)[0]
    assert truck[:,1].max() > 2.7
    for arch in (6,27,40,42):
        for clip in civicmoves.CLIPS:
            for u in (0,.5,1.):
                a, grip = characterart.mesh(arch,0,civicmoves.frame(clip,u),0,1)
                assert a[0][:,1].min() >= -.001 and grip, (arch,clip,u)
    print('mesh OK')


def rescue():
    for kind in ("fire", "amb"):
        sim = scene()
        sim.stats = {}
        target = actors.Ped() if kind == "amb" else actors.Body(40., 5., 0.)
        target.x, target.y, target.h = 40., 5., 0.
        target.mode, target.hp = "dead", 0
        job = services.Job(kind, target, 40., 5., 0)
        job.body = actors.Body(30., 5., 0.)
        sim.bodies.append(job.body)
        job.state = "work"
        sim.services._crew(job, 2 if kind == "amb" else 3, 40 if kind == "amb" else 6, 0)
        sim.services._leave = lambda j: setattr(j, "state", "leave")
        flash, poses = 0, set()
        for i in range(1200):
            sim.services._step(job, 1/60)
            flash += int(rescueart.flash(job))
            poses.update(p.pose for p in job.crew)
            if job.state == "leave":
                break
        assert job.state == "leave"
        if kind == "amb":
            assert 0 < flash < 16 and target.hp > 0
            assert sum(a[0]=="defib" for a, kw in sim.log)==1
            assert {"pads","compress","clear"} <= poses
        else:
            assert target.out and target.fire_lvl == 0 and "spray" in poses
    print('rescue OK')


def waste():
    sim = scene()
    g = garbage.Garbage(sim,[dict(x=0,y=4,yaw=0,seed=10,cap=1.3)])
    c = NS(x=0.,y=0.,h=0.,gz=0.,kind=garbage.truck_kind())
    j = garbage.Job(g,0,c)
    g._start(j)
    done = set()
    for i in range(900):
        g.t = i/30
        g._step(j,1/30)
        for key in ('held','flight','mop'):
            if getattr(j,key):
                done.add(key)
    assert len(done)==3, done
    pieces = [(4.,0.,1.,.2,0.,0),(4.,0.,1.,.2,0.,2),(4.,0.,1.,.1,0.,1)]
    streetmess.push(sim.w,pieces,c,3.,.1)
    assert len(pieces)==2 and pieces[0][2]>pieces[1][2]>1.
    b = actors.Body(0,0,0,vehicles.TRACTOR,0)
    sim.bodies.append(b)
    for i in range(100):
        b.x=i
        g.mess.update(g,.1,0,0)
    assert g.mess.drops and g.mess.loads[id(b)][4]>=4
    _, x, y, *_ = g.mess.drops[-1]
    c = actors.Body(x-4,y,0,vehicles.WASHER,0)
    g.wash.active = {c:(3.,0)}
    before = len(g.mess.drops)
    g.mess.update(g,.1,0,0)
    assert len(g.mess.drops)<before
    a = gl3d.trailer_arrays(False,vehicles.TRACTOR,0)
    low = gl3d.trailer_arrays(False,vehicles.TRACTOR,-4)
    assert low[0][:,1].max()<a[0][:,1].max()
    print('waste OK')


def graphics():
    import pyray as rl
    import render
    rl.set_trace_log_level(rl.LOG_WARNING)
    rl.set_config_flags(rl.FLAG_WINDOW_HIDDEN)
    rl.init_window(640, 480, "Service rendering checks")
    v = rl.Vector3
    sim = scene()
    sim.w.level = lambda x,y,h: sim.w.ground_y(x,y)
    rect = (-100,-100,100,100)
    cv = crews.Crews(sim).start(0,1)
    cv._paint(cv.s0, cv.s0+4)
    truck = actors.Body(0,0,0,pajak.TOW,0)
    truck.az, truck.fade = -8.7, 1.
    p = actors.Ped()
    p.x,p.y,p.gz,p.h = 3., 1., 0., 0.
    hand = (3.4,1.24,1.05)
    fire = services.Job("fire",truck,0,0,0)
    fire.state, fire.body, fire.crew = "work",truck,[p]
    sim.services.jobs.append(fire)
    renderer = NS(w=sim.w,_hose_hands={id(p):hand})
    g = garbage.Garbage(sim,[dict(x=0,y=4,yaw=0,seed=10,cap=1.3)])
    job = garbage.Job(g,0,NS(x=0.,y=0.,h=0.,gz=0.,kind=garbage.truck_kind()))
    g._start(job)
    g.jobs[0] = job
    for i in range(500):
        g.t = i/30
        g._step(job,1/30)
        if i%5:
            continue
        rl.begin_drawing()
        rl.begin_mode_3d(rl.Camera3D(v(10,9,10),v(0,0,0),v(0,1,0),55,0))
        cv.cr.draw3d(rect,sim.w.ground_y,rl)
        g.tools(rl,v,{},0.)
        render.Renderer._service_hoses(renderer,sim,rect)
        pajakrig.draw(rl,truck,(-1.,3.45,-8.6),(1.2,-1.2),.85,i*.09,i*.09,-.1)
        rl.end_mode_3d()
        rl.end_drawing()
    rl.close_window()
    print("graphics OK")


if __name__ == "__main__":
    if "--city" in sys.argv:
        sites()
    towing()
    painting()
    waste()
    rescue()
    mesh()
    if "--graphics" in sys.argv:
        graphics()
