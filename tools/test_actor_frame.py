"""Cross-check frame data and shard ownership against the original spatial algorithms."""
from pathlib import Path
import math
import random
import sys
import unittest
from types import SimpleNamespace as NS

import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
import actors
import frame_native
import render
import shards
import trafficproc


class ActorFrames(unittest.TestCase):
    def setUp(self):
        self.rng = random.Random(551)

    def position(self, i):
        x,z = (self.rng.uniform(-170,170) for _ in range(2))
        return NS(x=x,y=z,az=1.5,gz=None if i%7 else 2.,mode="walk" if i%9 else "ko",
                  down_t=0.,kind=0,rest_n=i%85,player_car=False,ctl=None,vx=0.,vy=0.,w=0.)

    @unittest.skipUnless(frame_native.kernels, "requires native extension")
    def test_cells_and_contacts(self):
        for size in (0,1,100,1024,2117):
            bodies = [self.position(i) for i in range(size)]
            if size > 1:
                bodies[0].x,bodies[0].y = -20.,20.
                bodies[1].x,bodies[1].y = -20.01,19.99
            self.assertEqual(frame_native.kernels.body_pairs(bodies,actors._RAD),actors.body_pairs(bodies))
            grid = frame_native.kernels.SpatialGrid(bodies,10.)
            ref = {}
            for b in bodies:
                ref.setdefault((math.floor(b.x*.1),math.floor(b.y*.1)),[]).append(b)
            for x in range(-19,20):
                for z in range(-19,20):
                    expected = [b for i in range(x-1,x+2) for j in range(z-1,z+2) for b in ref.get((i,j),())]
                    self.assertEqual(grid.near(x,z),expected or None)

    @unittest.skipUnless(frame_native.kernels, "requires native extension")
    def test_visibility(self):
        groups = [[self.position(i) for i in range(n)] for n in (260,79,602)]
        hidden = groups[1][0]
        hidden.x,hidden.y = 0.,-50.
        groups[0][0].gz = float("nan")
        groups[1][2].az = None
        ref = frame_native.ActorView(*groups)
        native = frame_native.kernels.ActorView(*groups)
        def ground(x,z):
            return (x-z)*.05
        for sign in (-1,1):
            fr = render.Frustum.__new__(render.Frustum)
            fr.p,fr.f,fr.r,fr.u = (0.,5.,0.),(0.,0.,sign),(sign,0.,0.),(0.,1.,0.)
            fr.th,fr.tv,fr.kh,fr.kv,fr.far = 1.,.5,math.sqrt(2.),math.sqrt(1.25),140.
            for view in (fr,None):
                for far2 in (60.**2,90.**2,105.**2,1e18):
                    args = (-120.,-130.,130.,149.),view,hidden,far2,ground
                    self.assertEqual(native.visible(*args),ref.visible(*args))
                    self.assertIn((hidden,hidden.az),native.visible(*args)[1])
            self.assertEqual(native.casters(20.*sign,-50.),ref.casters(20.*sign,-50.))

    @unittest.skipUnless(frame_native.kernels, "requires native extension")
    def test_driver_perception(self):
        # Exercise the actual installed methods against their Python definitions.
        original = {fn.__name__: fn for cls, _, fn in frame_native._installed if cls is actors.Traffic}
        tr = actors.Traffic.__new__(actors.Traffic)
        tr.hash, tr.hblk = {}, {}
        tr.w = NS(on_zebra=lambda x,y: abs(x+y)<11., edges=[{"len":120.}])
        tr._ref = lambda e,d,s,offset: (s-60., offset, 0.)
        road = {(0,1):[]}
        r = self.rng
        cars = []
        for i in range(350):
            x,y = r.uniform(-55,55),r.uniform(-55,55)
            cell = math.floor(x/16),math.floor(y/16)
            z = 4. if i%7 == 1 else 0.
            if i%3:
                obj = actors.Car.__new__(actors.Car)
                obj.x,obj.y,obj.h,obj.kind,obj.gz = x,y,r.uniform(-math.pi,math.pi),0,z
                obj.v,obj.rev = r.uniform(0,20), int(i%8==0)
                obj.e,obj.d,obj.s,obj.lane,obj.lidx,obj.shift,obj.avoid,obj.nxt = 0,1,x+60.,y,0,0.,0.,None
                row = (x,y,1.,2.,obj,obj.h,z)
                road[0,1].append(obj)
                cars.append(obj)
            else:
                obj = NS(vx=r.uniform(-3.,3.),vy=r.uniform(-3.,3.))
                row = (x,y,.35,.3,obj,None,z if i%2 else None)
            tr.hash.setdefault(cell,[]).append(row)
        for (x,y),rows in tr.hash.items():
            tr.hblk.setdefault((x>>2,y>>2),[]).append((x,y,[o for o in rows if o[5] is not None]))
        for i,c in enumerate(cars):
            c.y += .3  # a peer may move after the tick's hash was built
            for name,args in [("scan",(c,45.)),("scan",(c,6.,0.,.5,True,-1.)),
                              ("scan",(c,15.,.5,0.,False,-.2,c.h+.05,False)),
                              ("_cross",(c,)),("_ped_gap",(c,)),("_route_gap",(c,tr.w.edges[0],42.,road))]:
                tr.lead = None
                expected = original[name](tr,*args)
                lead,tr.lead = tr.lead,None
                self.assertEqual(getattr(tr,name)(*args),expected)
                self.assertIs(tr.lead,lead)

    def test_towing(self):
        car = self.position(0)
        sim = NS(bodies=[], traffic=NS(cars=[]), peds=NS(list=[]), pajak=NS(job=NS(car=car,working=True)))
        for bodies in ([],[car]):
            sim.bodies = bodies
            self.assertEqual(frame_native.actor_view(sim).casters(car.x,car.y)[1],[car])

    def test_shard_ownership(self):
        for n in (2,3,8):
            sh = shards.Shards(n,-70.,70.)
            borders = tuple(map(float,sh.edges))
            points = [self.rng.uniform(-200,200) for _ in range(300)]
            points.extend(b+delta for b in borders for delta in (-55.,-8.,0.,8.,55.))
            old = [self.rng.randrange(n) for _ in points]
            cars = [NS(x=x,uid=i,e=0,s=99. if i%7==0 else 0.,d=1,
                       claim=(0,1) if i%5==0 else None) for i,x in enumerate(points)]
            road = {"a":0,"b":1,"pts":[(-90.,0.),(0.,0.)],"len":100.}
            tr = NS(w=NS(edges=[road]),APPR=15.,junctions={1},junction_complex={},_node_edges={1:[0]})
            proc = trafficproc.TrafficProc.__new__(trafficproc.TrafficProc)
            proc.tr,proc.owner,proc.n,proc.handoffs = tr,dict(enumerate(old)),n,0
            proc._snapshot = lambda c: c.x
            kills = [set() for _ in range(n)]
            adds,ghosts = [[[] for _ in range(n)] for _ in range(2)]
            counts = proc._partition(cars,borders,kills,adds,ghosts)
            expected = sh.assign(points,old)
            for i,c in enumerate(cars):
                if (c.claim or c.s>=85.) and abs(c.x)<=tr.APPR:
                    expected[i] = trafficproc._assign1(borders,0.)
            self.assertEqual(counts,np.bincount(expected,minlength=n).tolist())
            self.assertEqual(proc.owner,dict(enumerate(expected)))
            self.assertEqual(proc.handoffs,int(np.count_nonzero(expected!=old)))
            for wi,indices in enumerate(sh.ghost_for(points,expected,extra=tr.APPR)):
                self.assertEqual(ghosts[wi],[(i,points[i]) for i in indices])
                self.assertEqual(kills[wi],{i for i in range(len(points)) if old[i]==wi!=expected[i]})
                self.assertEqual(adds[wi],[(i,x) for i,x in enumerate(points) if old[i]!=wi==expected[i]])


if __name__ == "__main__":
    unittest.main()
