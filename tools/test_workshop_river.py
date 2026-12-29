"""Run from root with --render for actual GL, input, and optional --audio for sound assets."""
import json
import math
from pathlib import Path
import random
import sys
import tempfile
import time
from types import SimpleNamespace as NS
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/"src"),str(ROOT)]
import pyray as rl
from sandboxes.runtime import manager,sites
from sandboxes.activities import fishing as fish, vulcanizer as shop
from sandboxes.activities.ajvar import shelf


class Jobs(unittest.TestCase):
    def test_thirteen_baits(self):
        b = fish.baits
        self.assertEqual(len(b.NAMES),13)
        self.assertEqual(len(set(b.PROFILES)),13)
        mascot = b.Mascot(242)
        seen = set()
        for i,name in enumerate(b.NAMES):
            mesh = b.body(i)
            self.assertTrue(10000<=len(mesh[0])//3<=20000)
            self.assertEqual(len(mesh[0]),len(mesh[2]))
            g = NS(bait=i,time=1.)
            self.assertEqual(len(b.LINES[name]),6)
            for event,rows in enumerate(b.LINES[name]):
                self.assertEqual(len(rows),5)
                for _ in range(5):
                    mascot.speak(g,event)
                    self.assertIn(mascot.msg,rows)
                    self.assertNotIn(mascot.msg,seen)
                    seen.add(mascot.msg)
            wait,life,window = b.timing(i,10.,35.,False,1.)
            self.assertGreater(life,0.)
            self.assertLess(life,b.timing(i,10.,10.,True,0.)[1])
            self.assertGreater(window,1.)
        self.assertEqual(len(seen),390)
        self.assertLess(b.timing(0,12,35,False,1)[1],b.timing(0,12,35,False,1)[0])
        self.assertGreater(b.timing(2,12,35,False,1)[1],b.timing(2,12,35,False,1)[0])

    def test_bank_and_bridge(self):
        from sandboxes.activities.fishing_bank import Seat,Bystanders
        import vehicles
        p = NS(x=0.,y=0.,h=0.,az=1.,z=0.)
        w = NS(wet=lambda x,y,h:x>4,surface=lambda x,y:0,ground_y=lambda x,y:0,
               deck_h=lambda x,y:None,dgrid=True)
        sim = NS(w=w,walker=p,peds=NS(list=[]))
        seat = Seat(sim)
        self.assertFalse(seat.standing)
        self.assertEqual(seat.target(NS(x=640),1.),(31.,0.,31.,True))
        w.deck_h = lambda x,y:1. if x<5 else None
        w.surface = lambda x,y:1
        bridge = Seat(sim)
        self.assertTrue(bridge.standing and bridge.bridge)
        self.assertEqual(bridge.target(NS(x=640),1.)[2],40.)
        w.deck_h = lambda x,y:1.
        self.assertIsNone(sites.water_view(w,p))
        self.assertFalse(bridge.target(NS(x=640),1.)[-1])
        crowd = Bystanders()
        g = NS(seat=seat,sim=sim,time=5.,t=1.,wait=7.,state="wait",speech=0,rng=random.Random(3),say=lambda *a:None)
        crowd.update(g)
        self.assertFalse(crowd.until)
        arch = next(i for i in vehicles.WALKERS if vehicles.PED_IDS[i] not in vehicles.CHILDREN)
        sim.peds.list.append(NS(mode="walk",remote=False,x=1.,y=0.,gz=1.,arch=arch))
        g.time += 2
        crowd.update(g)
        self.assertGreater(crowd.until,g.time)
        with patch.object(rl,"is_key_pressed",return_value=True):
            crowd.update(g)
        self.assertEqual(g.wait,10.)
        self.assertTrue(crowd.brag)
    def test_faces_and_fit(self):
        for seed in range(40):
            j = shop.Wheel(seed,0)
            self.assertEqual(len(j.holes),2)
            for i,z in enumerate(j.spin()):
                k = round(math.atan2(z.imag,z.real)*12/math.pi)%24
                j.clip(i,k,abs(z))
                self.assertAlmostEqual(abs(j.residual(i)),2*abs(z))
                j.clip(i,k,0)
                j.clip(i,(k+12)%24,round(abs(z)))
                self.assertAlmostEqual(abs(j.residual(i)),0)
            self.assertEqual(len(j.faults()),2)
            j.tyre = j.required
            j.pressure = j.goal
            self.assertEqual(j.faults(),[])

    def test_tension(self):
        for fps in (15,60,144):
            for seed in range(20):
                f = fish.Line(random.Random(seed),seed%3,False,7,.6,32)
                result = None
                for i in range(90*fps):
                    result = f.advance(1/fps,2.4/fps if f.tension<.65 else 0,f.tension>.72)
                    if result:
                        break
                self.assertEqual(result,"net")
        for winding,loss in ((0,"Лабав конец"),(1,"Пукна конецот")):
            f = fish.Line(random.Random(4),2,True,18,0,35)
            for _ in range(800):
                reason = f.advance(.025,winding,not winding)
                if reason:
                    break
            self.assertEqual(reason,loss)
            self.assertTrue(f.history)

    def test_sites(self):
        p = NS(x=0,y=0,z=0,az=1)
        w = NS(surface=lambda x,y:0,ground_y=lambda x,y:0,wet=lambda x,y,z:x>5,
               wash_bays={"shop":(3,0,0)})
        s = NS(walker=p,w=w,mode="foot",wanted=None,clock=NS(hour=12))
        self.assertEqual(sites.offer(s,0.)[0],"fishing")
        w.surface = lambda x,y:2
        self.assertIsNone(sites.offer(s,0.))
        s.car = NS(x=0,y=0,kind=0,speed=0,alive=True)
        s.mode = "car"
        self.assertEqual(sites.offer(s,0.),("vulcanizer","shop"))
        s.car.speed = 9
        self.assertIsNone(sites.offer(s,0.))

    def test_records(self):
        car = NS(flat_tires=2)
        s = shop.Scene.__new__(shop.Scene)
        s.sim,s.job,s.kind,s.site,s.done = NS(car=car),shop.Wheel(5,0),0,"bay",False
        s.samples,s.data = {},{}
        s.job.tyre = s.job.required
        s.finish()
        s.finish()
        self.assertEqual(car.flat_tires,1)
        f = fish.Scene.__new__(fish.Scene)
        f.data,f.site,f.sim,f.rng = s.data,("Кеј",False,17,0),True,random.Random(1)
        f.weather()
        f.bait = 1
        for i in range(30):
            f.done = False
            f.fish = fish.Line(f.rng,1,False,17,0,29)
            f.log(True)
            f.log(False)
        disk = json.loads(json.dumps(shelf.snapshot(s.data)))
        self.assertEqual(len(disk["tyre_slips"]),1)
        self.assertEqual(len(disk["fishing_log"]),25)
        self.assertTrue(all(r["released"] for r in disk["fishing_log"]))
        self.assertGreaterEqual(disk["fishing_best"]["kg"],max(r["kg"] for r in disk["fishing_log"]))


def render():
    import font
    rl.set_config_flags(rl.FLAG_WINDOW_HIDDEN)
    rl.init_window(1280,720,"activity tests")
    audio = "--audio" in sys.argv
    if audio:
        rl.init_audio_device()
    font.load()
    def frame(s,x=0,y=0,click=False,down=False,dt=.025):
        rl.begin_drawing()
        ui = manager.Canvas()
        ui.x,ui.y,ui.click,ui.down = x,y,click,click or down
        rl.begin_mode_2d(ui.camera)
        s.delay = 0.
        assert s.frame(ui,dt)
        rl.end_mode_2d()
        rl.end_drawing()

    for key in ("vulcanizer","fishing"):
        game = shop if key=="vulcanizer" else fish
        s = game.Scene(None,{},"",1)
        s.prepare(.01 if audio else 0)
        assert s.setting.id!=rl.rl_get_shader_id_default() and s.material.id!=rl.rl_get_shader_id_default()
        if audio:
            assert len(s.streams)==len(s.samples)==4
        with patch.object(rl,"is_key_pressed",side_effect=lambda k:k==rl.KEY_ESCAPE):
            frame(s)
        assert s.leave and not s.data
        frame(s,465,399,True)
        assert not s.leave
        if key=="vulcanizer":
            for _ in range(4):
                frame(s,735,508,True)
                frame(s,735,606,down=True)
                frame(s,735,508,down=True)
            frame(s)
            j = s.job
            s.socket = j.socket
            def handle_bolts(direction):
                for i in shop.ORDER:
                    x,y = shop.point(i*4.8,87)
                    frame(s,x,y,True)
                    for n in range(11):
                        a = n*.7*direction
                        frame(s,x+55*math.cos(a),y+55*math.sin(a),down=True)
                    frame(s)
            handle_bolts(-1)
            frame(s,480,362,True)
            assert s.stage==2
            for k in j.holes:
                s.angle = 6-k
                frame(s,480,572,True)
            frame(s,940,556,True)
            bad = next(i for i,t in enumerate(j.stock) if t[0]!=j.diameter)
            frame(s,930,341+63*bad,True)
            assert s.stage==3
            frame(s,930,341+63*j.stock.index(j.required),True)
            while j.pressure<j.goal:
                frame(s,441,530,down=True,dt=.075)
            frame(s,968,554,True)
            for face in range(2):
                frame(s,932,470,True)
                s.spin = .01
                frame(s)
                z = j.measurement[face]
                s.face,s.grams = face,round(abs(z))
                frame(s,*shop.point(12+math.atan2(z.imag,z.real)*12/math.pi,149),True)
            assert not j.faults()
            s.spin = .01
            frame(s)
            frame(s,940,550,True)
            handle_bolts(1)
            s.worst = 2.
            frame(s,dt=7)
            assert s.road_result and not s.data
            frame(s,1120,545,True)
            for _ in range(143):
                with patch.object(rl,"is_key_down",side_effect=lambda k:k==rl.KEY_A and s.lane>.03):
                    frame(s,dt=.05)
            assert s.done
        else:
            for i in range(12,-1,-1):
                frame(s,(100 if i<7 else 185)+i%7*166,550+i//7*53,True)
                assert s.bait==i and s.mascot.name==fish.BAIT[i]
                frame(s)
            frame(s,975,150,True)
            frame(s,621,368,True)
            frame(s,621,346,down=True,dt=.76)
            frame(s)
            frame(s,dt=.81)
            frame(s,620,368,True)
            assert s.state=="lost"
            frame(s,522,457,True)
            frame(s,621,368,True)
            frame(s,621,368,down=True,dt=.33)
            frame(s)
            frame(s,dt=.8)
            frame(s,621,368,True,dt=s.wait+.5)
            assert s.state=="fight"
            frame(s)
            s.fish.length = 1.
            frame(s)
            assert s.state=="net"
            frame(s)
            frame(s,s.x,s.y,True)
            assert s.state=="caught"
            frame(s,710,585,True)
            assert s.glaze.id!=rl.rl_get_shader_id_default()
            assert s.done and s.data["fishing_log"][0]["released"]
        frame(s)
        with tempfile.TemporaryDirectory() as output, patch("sandboxes.activities.workbench.ROOT",Path(output)):
            s.snapshot()
            assert s.message.endswith(".jpg") and Path(s.message).exists(),s.message
        start = time.perf_counter()
        for _ in range(40):
            frame(s)
        print(key,"OK • final frame mean",round((time.perf_counter()-start)*25,2),"ms")
        s.close()
    if audio:
        rl.close_audio_device()
    rl.close_window()


def city():
    import world
    w = world.World("data/cache/world",lean=True,navigation=False)
    sim = NS(w=w,mode="car",wanted=None,clock=NS(hour=17.5),
             car=NS(kind=0,speed=0,alive=True))
    assert w.wash_bays
    for name,(x,y,_) in w.wash_bays.items():
        sim.car.x,sim.car.y = x,y
        assert sites.offer(sim,0.)==("vulcanizer",name)
    print(len(w.wash_bays),"service bays")
    sim.mode = "foot"
    sim.walker = p = NS(z=0)
    found = 0
    assert w.hgt is not None
    for k,value in enumerate(w.hgt):
        if not value&4 or k%19:
            continue
        x = (k%w.ncx+.5)*w.cell-w.hx
        y = (k//w.ncx+.5)*w.cell-w.hy
        if not w.wet(x,y,-1e6):
            continue
        for dx,dy in sites.RAYS:
            p.x,p.y = x+dx*5,y+dy*5
            p.az = w.ground_y(p.x,p.y)
            hit = sites.offer(sim,.6)
            if hit:
                assert hit[0]=="fishing" and hit[1][2:]==(17.5,.6)
                assert not w.wet(p.x,p.y,p.az)
                found += 1
                break
        if found>=80:
            break
    print(found,"bank samples")
    assert found>0


if __name__=="__main__":
    result = unittest.main(argv=[sys.argv[0]],exit=False)
    if not result.result.wasSuccessful():
        sys.exit(1)
    if "--city" in sys.argv:
        city()
    if "--render" in sys.argv:
        render()
