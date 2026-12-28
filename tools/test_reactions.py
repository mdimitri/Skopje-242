"""Exercise the six reactions with real pedestrians, service jobs and shared litter."""
from test_civic import scene, actors, garbage, services, NS, math, vehicles
import streetreactions as reactions
import markets


def setup(x=4, y=8):
    sim = scene()
    sim.pajak = NS(job=None)
    sim.garbage = garbage.Garbage(sim,[dict(x=0,y=4,yaw=0,seed=10,cap=1.3)])
    sim.garbage.t = 10
    sim.reactions = r = reactions.Reactions()
    r.rng.seed(1)
    p = actors.Ped()
    p.x,p.y,p.gz,p.h,p.arch=x,y,0.,0.,1
    sim.peds.list.append(p)
    return sim,r,p


def run():
    sim,r,p = setup()
    job = sim.pajak.job = NS(stage="lift",t=10,spot=(0,7,0),owner=p,return_at=2)
    r.update(sim,.1)
    assert r.roles[p][0]=="film"
    r.update(sim,.1)
    assert p.pose=="film"
    r.update(sim,26)
    assert p.mode=="walk" and not r.roles
    sim,r,p = setup(4,3)
    g = sim.garbage
    g.mess.drops.append([1.,4.,3.,.3,0])
    r.update(sim,.1)
    r.update(sim,.45)
    assert p.pose=="skid"
    g.mess.drops.clear()
    r.update(sim,5.)
    p.x+=.6
    r.update(sim,.11)
    assert not r.prints[-1][-1]
    sim,r,p = setup()
    sim.npc_life = NS(index=NS(by_cat=["shop"],nearest_poi=lambda *a,**kw: (4,8,"shop")))
    sim.garbage.mess.drops.append([0.,4.,6.,.2,0])
    r.last["smell"]=12
    r.update(sim,.1)
    r.update(sim,3.)
    assert p.pose=="pour" and not sim.garbage.mess.drops
    sim,r,p = setup()
    worker = actors.Ped()
    worker.x,worker.y,worker.mode,worker.arch = 2.,8.,"crew",1
    sim.peds.list.append(worker)
    sim.crews=NS(now=10,paint={(0,0):[(3.,8.,5.,8.,.08,1,6)]},convoys=[NS(workers=[[worker]])])
    r.update(sim,.1)
    assert worker.offender is p
    r.update(sim,2.)
    p.x+=.6
    r.update(sim,.11)
    assert r.prints[-1][-1]
    sim,r,p = setup(5,4.9)
    c = actors.Car()
    c.x,c.y,c.h,c.gz,c.v,c.kind=0.,0.,0.,0.,4.,vehicles.WASHER
    sim.traffic.cars.append(c)
    sim.parked,sim.mode = {},"car"
    sim.garbage.wash.update(sim,1.,0.,0.)
    r.update(sim,.1)
    for expected in ("drench","shake","argue"):
        r.update(sim,.83)
        assert p.pose==expected,(p.pose,expected)
    sim,r,p = setup()
    j=services.Job("fire",None,0,0,0)
    j.crew,j.mishap,j.spray_t=[p],(p,1.,1.5),1.85
    p.pose="spray"
    r.hose(sim,j)
    assert abs(p.whip_angle)>1 and reactions.nozzle(p,(0,1,0))[1]<.5
    j.spray_t=4
    r.hose(sim,j)
    assert not p.whip and not p.whip_angle
    sim,r,p = setup()
    g = sim.garbage
    j = garbage.Job(g,0,NS(x=0.,y=0.,h=0.,gz=0.,kind=garbage.truck_kind()))
    g._start(j)
    for i in range(470):
        g._step(j,1/30)
    assert j.scatter and "spill" in j.snd
    pieces = [q[2] for q in j.scatter]
    for i in range(120):
        g._step(j,1/30)
    assert all(q in g.sites[0]["_spill"] for q in pieces)
    print("All six street reactions OK")


if __name__=="__main__":
    run()
