"""Run with --city to also verify the published GLBs against the installed city."""
import json
import math
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import markets

CITY = "--city" in sys.argv
if CITY:
    sys.argv.remove("--city")


class Markets(unittest.TestCase):
    def setUp(self):
        self.w = SimpleNamespace(market_rows=[(0,0,0,5,False), (12,3,math.pi/2,2,True)],
                                 ground_y=lambda x,z: 2., cgrid={}, cg=16)
        self.r = SimpleNamespace(w=self.w, frustum=SimpleNamespace(p=(0,2,0)),
                                 _in=lambda *args: True, _gait=lambda *args: 21)

    def poses(self,h,t=0):
        peds, shadows = [], []
        markets.crowd(self.r,None,h,t,peds,shadows)
        self.assertEqual(len(shadows),len(peds))
        self.assertEqual(len(set(p[-1] for p in peds)),len(peds))
        return peds

    def test_counter_cache(self):
        import marketart
        self.w.market_types = ["bit","flowers"]
        self.w.th = lambda x,z: x-z
        cache = {}
        bays = list(marketart.nearby(self.w,0,0,35,cache))
        self.assertEqual(len(bays),12)
        self.w.th = lambda *a: self.fail("cached row read terrain twice")
        self.assertEqual(list(marketart.nearby(self.w,0,0,35,cache)),bays)
        self.assertEqual(list(marketart.nearby(self.w,0,0,2,cache)),[])
        for pattern,x,y,z,angle,pos in bays:
            self.assertAlmostEqual(y,x-z+.1)
            self.assertAlmostEqual(pos.y,y,places=5)
        self.assertEqual(pattern,24)

    def test_shift(self):
        self.assertFalse(self.poses(6.99))
        self.assertEqual(len(self.poses(7)),12)
        self.assertEqual(len(self.poses(12)),25)
        self.assertNotEqual(self.poses(12)[1::2],self.poses(12,1)[1::2])
        self.assertFalse(self.poses(19))
        self.r.frustum.p = (500,0,0)
        self.assertFalse(self.poses(12))

    def test_browsers_and_contact(self):
        import actors
        p = actors.Walker(0,0,0)
        self.w.points_near = lambda *a: ()
        self.w.edges_near = lambda *a: ()
        p.az=2.
        sim = SimpleNamespace(w=self.w,walker=p,sim_t=1.,clock=SimpleNamespace(hour=12))
        for tick in range(60):
            sim.sim_t=tick*.2
            people=self.poses(12,sim.sim_t)
            aisle=[a for a in people if a[-1][0]=="aisle"]
            self.assertEqual(len(aisle),1)
            for person in (aisle[0],people[1]):
                p.x,p.y = p.lx,p.ly = person[0]+.1,person[2]
                markets.avoid_people(sim)
                self.assertGreaterEqual(math.hypot(p.x-person[0],p.y-person[2]),.549)
        self.w.market_types=["bit","street_bit"]
        markets.counters(self.w)
        walls = set(w for group in self.w.cgrid.values() for w in group)
        self.assertTrue(any(abs(z-3.268)<.001 for x,z,*_ in walls))

    def test_performances(self):
        import marketmoves as moves
        import gl3d
        import numpy as np
        self.assertEqual(len(moves.CLIPS),32)
        samples = set()
        for i,clip in enumerate(moves.CLIPS):
            poses = []
            for step in (0,26,56,84,moves.STEPS-1):
                frame = moves.BASE+i*moves.STEPS+step
                arrays,_ = gl3d.ped_visual(8,0,frame,0,3,with_normals=True)
                self.assertEqual(len(set(map(len,arrays))),1)
                self.assertTrue(all(np.isfinite(a).all() for a in arrays))
                poses.append(arrays[0].tobytes())
            self.assertEqual(poses[0],poses[-1],clip[0])
            self.assertEqual(len(set(poses)),4,clip[0])
            samples.add(poses[2])
        self.assertEqual(len(samples),32)
        seen = set()
        for i in range(192):
            active = [p for p in self.poses(12,i*.5) if moves.active(p[6])]
            self.assertLessEqual(len(active),6)
            for p in active:
                clip = (p[6]-moves.BASE)//moves.STEPS
                self.assertEqual(clip//16,p[-1][-1]%2)
                seen.add(clip)
        self.assertEqual(len(seen),32)

    def test_transaction(self):
        import marketmoves as moves
        for clip in (7,8,9):
            for tick in range(moves.STEPS):
                t = tick/(moves.STEPS-1)
                send,x,y = moves.exchange(clip,t)
                receive,u,v = moves.exchange(clip+16,t)
                self.assertNotEqual(send,receive)
                self.assertAlmostEqual(x+u,2*moves.DISTANCE)
                self.assertAlmostEqual(y+.3,v+.1)
        for t in range(96):
            active = [p for p in self.poses(12,t*.25) if moves.active(p[6])]
            pairs = {}
            for p in active:
                _,row,side,slot = p[-1]
                pairs.setdefault((row,side,slot//2),[]).append(p)
            for seller,shopper in pairs.values():
                self.assertEqual(shopper[6]-seller[6],16*moves.STEPS)
                self.assertAlmostEqual(math.hypot(shopper[0]-seller[0],shopper[2]-seller[2]),2*moves.DISTANCE)

    @unittest.skipUnless(CITY,"full mesh sweep")
    def test_counter_clearance(self):
        import marketmoves as moves
        import gl3d
        import numpy as np
        for i,clip in enumerate(moves.CLIPS):
            h = moves.BOARD if i<16 else moves.AISLE
            for tick in range(moves.STEPS):
                for actor in (1,75):
                    frame = moves.BASE+i*moves.STEPS+tick
                    xyz = gl3d.ped_visual(actor,0,frame,0,3)[0][0]
                    x,y,z = xyz.T
                    self.assertFalse(np.any((x>moves.EDGE)&(y<h-.0001)),(actor,clip[0],tick))
                    self.assertFalse(np.any((x>moves.EDGE)&(abs(z)>.34)),(actor,clip[0],tick))

    def test_market_voices(self):
        import random
        events = []
        sim = SimpleNamespace(w=self.w, clock=SimpleNamespace(hour=12), sim_t=0,
                              rng=random.Random(44), peds=SimpleNamespace(list=[
                                  SimpleNamespace(mode="walk",x=0,y=0,arch=1,pid=22)]),
                              ev=lambda kind,**data: events.append(data))
        for _ in range(90):
            markets.update(sim,0,0)
            sim.sim_t = sim.market_next
        lines = [e["text"] for e in events]
        for pool in (markets.ASIDES,markets.CALLS):
            self.assertTrue(set(lines).intersection(pool))
        self.assertTrue(any((a,b) in markets.BARGAINS for a,b in zip(lines,lines[1:])))
        self.assertTrue(all("#" in e["who"] and 0<len(e["text"])<=90 for e in events))
        markets.update(sim,500,500)
        sim.sim_t += 10
        sim.clock.hour = 21
        markets.update(sim,0,0)
        self.assertEqual(len(events),90)

    def test_clear_aisles(self):
        markets.counters(self.w)
        walls = {w for group in self.w.cgrid.values() for w in group}
        self.assertEqual(len(walls),12)
        for ax,az,bx,bz in walls:
            if max(ax,bx)<10:
                self.assertGreater(min(abs(az),abs(bz)),1.5)
            else:
                self.assertLess(max(ax,bx),12)

    @unittest.skipUnless(CITY,"requires local Ultra assets and world")
    def test_installed(self):
        from world import World
        import shapely as sh
        from market_sites import SITES
        w = World(str(ROOT/"data/cache/world"),navigation=False)
        expected = []
        for key,*_ in SITES:
            asset, = json.loads((ROOT/f"assets/buildings/osm_market_{key}/manifest.json").read_bytes())
            expected.extend(asset["market"]["rows"])
        self.assertEqual(len(w.market_shells),sum(int(s[-1]) for s in SITES))
        self.assertEqual(len(w.market_rows),len(expected))
        walls = []
        for row in expected:
            self.assertTrue(any(math.dist(row,r)<.01 for r in w.market_rows),row)
        for x,z,a,n,small in w.market_rows:
            c,s = math.cos(a),math.sin(a)
            def point(u,v):
                return x+c*u-s*v,z+s*u+c*v
            v = -.7 if small else 0
            path = sh.LineString([point(-1.3*n,v),point(1.3*n,v)])
            x0,z0,x1,z1 = path.buffer(.36).bounds
            for i in range(math.floor(x0/w.cg),math.floor(x1/w.cg)+1):
                for j in range(math.floor(z0/w.cg),math.floor(z1/w.cg)+1):
                    for ax,az,bx,bz in w.cgrid.get((i,j),()):
                        self.assertGreater(path.distance(sh.LineString([(ax,az),(bx,bz)])),.36,(x,z))
            walls.append(path)
        print(len(walls),"open aisles,",sum(r[3]*(1 if r[4] else 2) for r in w.market_rows),"stalls")


if __name__=="__main__":
    unittest.main()
