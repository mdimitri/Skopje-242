"""Run from repository root. Add --render for hidden-window interaction checks."""
from pathlib import Path
import math
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/"src"),str(ROOT)]
from sandboxes.activities.ajvar import batch, shelf


class Stove(unittest.TestCase):
    def test_courtyard(self):
        from sandboxes.activities.ajvar import city
        w = SimpleNamespace(ground_y=lambda x,y: 0.)
        sim = SimpleNamespace(w=w, mode="foot", focus=lambda:(1,0,0,0),
                              walker=SimpleNamespace(az=0.), clock=SimpleNamespace(hour=15), sandbox_data={})
        courts = city.Courtyards([(0.,0.), (500.,0.)])
        heard = []
        with patch.object(city.rl,"is_key_pressed",return_value=True):
            courts.update(sim,.01,False,lambda *a: heard.append(a))
            self.assertIsNone(courts.request)
            courts.update(sim,.01,True,lambda *a: heard.append(a))
            self.assertEqual(courts.visible,[(0.,0.)])
            self.assertEqual(courts.request,"0,0")
            self.assertEqual(len(heard),1)
            courts.request = None
            sim.clock.hour = 20
            courts.update(sim,.01,True,None)
            self.assertIsNone(courts.request)
            sim.clock.hour = 9
            sim.walker.az = 6.
            courts.update(sim,.01,True,None)
            self.assertIsNone(courts.request)

    def test_first_visible_batch_has_no_uploads(self):
        from sandboxes.activities.ajvar import city
        w = SimpleNamespace(ground_y=lambda x,z:0.)
        courts = city.Courtyards([(0.,0.)])
        courts.visible = courts.locations
        courts.open = True
        cache = {}
        with patch.object(city,"rl"), patch.object(city.street,"rl"), patch.object(city.street,"build") as build:
            city.street.prepare(cache,lambda:None)
            self.assertEqual(len(cache),8)
            build.reset_mock()
            for courts.clock in range(110):
                courts.draw(w,[],cache)
            build.assert_not_called()

    def test_live_markers(self):
        from sandboxes.activities.ajvar import city
        w = SimpleNamespace(walk_spawn=True,hx=1e5,hy=1e5,ground_y=lambda x,z:0.,
                            surface=lambda x,z:0,wet=lambda *a:False)
        sim = SimpleNamespace(w=w,mode="foot",walker=SimpleNamespace(az=0.),
                              clock=SimpleNamespace(hour=17),sandbox_data={})
        courts = city.Courtyards(city.sites(w))
        self.assertEqual(len(courts.locations),len(city.LOCATIONS))
        saved = set()
        with patch.object(city,"rl"), patch.object(city.street,"draw") as draw:
            for x,z in courts.locations:
                sim.focus = lambda:(x,z)
                courts.update(sim,.01,True,lambda *a:None)
                saved.add(courts.request)
                peds = []
                courts.draw(w,peds,{})
                self.assertIn((x,.586,z),[c.args[2] for c in draw.call_args_list if c.args[1]=="stove"])
                self.assertGreaterEqual(len(peds),2)
                self.assertEqual(courts.request,courts.layout[x,z][1])
                draw.reset_mock()
        self.assertEqual(saved,{f"{round(x)},{round(z)}" for x,z in city.LOCATIONS})

    def test_courtyard_cycle(self):
        from sandboxes.activities.ajvar import city
        import ajvarmoves as moves
        w = SimpleNamespace(ground_y=lambda x,z:0.,surface=lambda x,z:0,points_near=lambda *a:(),wet=lambda *a:False)
        self.assertEqual(city.route(w,0,0,lambda angle:True),0)
        self.assertIsNone(city.route(w,0,0,lambda angle:False))
        w.surface = lambda x,z:3
        self.assertIsNone(city.route(w,0,0,lambda angle:True))
        self.assertEqual(len({s for group in city.INVITES for s in group}),30)
        cast = city.crew()
        def step(t):
            peds = []
            city.kitchen(w,0,0,t,cast,0.,peds,{})
            return peds
        with patch.object(city,"rl"), patch.object(city.street,"draw"):
            for t,clip in [(2,moves.SACK),(12,moves.EMPTY),(30,moves.TURN),(62,moves.STIR),(88,moves.FILL)]:
                peds = step(t)
                self.assertEqual([p[4] for p in peds[:2]],list(cast[:2]))
                self.assertEqual((peds[0][6]-moves.art.AJVAR_BASE)//moves.STEPS,clip)
            self.assertEqual(len(step(80)),2)
            self.assertEqual(step(95)[2][4],cast[2])
            self.assertGreater(step(104)[2][2],step(98)[2][2])
            self.assertLess(step(107.9)[2][1],0)
            self.assertEqual(len(step(109)),2)
            self.assertEqual(step(62),step(172))

    def test_watchers(self):
        from sandboxes.activities.ajvar import yard
        game = SimpleNamespace(time=1.,stage=0,spoken=0.,who="Баба",batch=batch.Batch(4))
        baba = yard.Watcher("Баба",-1)
        aunt = yard.Watcher("Тетка",1)
        for w in (baba,aunt):
            w.update(0,game)
        stopped = baba.x,baba.z
        walking = aunt.x,aunt.z
        for _ in range(24):
            game.time += 1/60
            for w in (baba,aunt):
                w.update(1/60,game)
        self.assertEqual(stopped,(baba.x,baba.z))
        self.assertNotEqual(walking,(aunt.x,aunt.z))
        self.assertAlmostEqual(baba.yaw,math.atan2(baba.z-yard.ORIGIN[2],-baba.x))
        game.time=5.
        before=baba.phase
        baba.update(.05,game)
        calm=baba.phase-before
        game.batch.peppers[0].heat[0]=1.
        before=baba.phase
        baba.update(.05,game)
        self.assertGreater(baba.phase-before,calm)
        self.assertNotEqual(stopped,(baba.x,baba.z))
        for _ in range(240):
            for w in (baba,aunt):
                w.update(.05,game)
                self.assertGreater(w.x*w.side,1.5)
                self.assertLess(w.z,-2.8)

    def test_reactions(self):
        from sandboxes.activities.ajvar import yard
        game = SimpleNamespace(time=8.,stage=1,spoken=0.,who="Баба",batch=batch.Batch.fixture(5,1))
        aunt = yard.Watcher("Тетка",1)
        for stage in range(1,7):
            game.stage=stage
            aunt.react("clap",game.time)
            start=aunt.phase
            aunt.update(.05,game)
            self.assertEqual(start,aunt.phase)
            game.time+=1.4
            aunt.update(.05,game)
            self.assertGreater(aunt.phase,start)

    def test_paddle_trail(self):
        depth=[]
        for thickness in (0.,1.):
            p=batch.Pot()
            p.level[28,28]=-1.
            for _ in range(30):
                p.move(1/60,None,thickness)
            depth.append(-p.level[28,28])
        self.assertGreater(depth[1],depth[0]*2)

    def test_spread(self):
        bread=batch.Spread()
        bread.stroke((-120,0))
        bread.stroke((120,0))
        self.assertEqual(bread.mask[60,90],255)
        before=bread.coverage
        bread.stroke(None)
        bread.stroke((120,80))
        self.assertGreater(bread.coverage,before)
        self.assertEqual(bread.mask[80,90],0)

    def test_roast_fire(self):
        cool,hot = batch.Batch(7),batch.Batch(7)
        cool.roast(30,fire=.25)
        hot.roast(30,fire=1.)
        self.assertGreater(hot.roasted,cool.roasted)
        hot.peppers[0].heat=[99.,0.]
        self.assertLess(hot.roasted,.5)
        for p in hot.peppers:
            p.heat=[batch.TARGET,0.]
        self.assertAlmostEqual(hot.roasted,.5)

    def test_roast_dialogue(self):
        from sandboxes.activities.ajvar.roast_lines import Banter,LINES
        lines=Banter(242)
        all_lines=set()
        for event,voices in LINES.items():
            n=sum(len(v) for v in voices.values())
            drawn=[lines.next(event) for _ in range(n)]
            self.assertEqual(len(set(drawn)),n)
            self.assertTrue(all(a[0]!=b[0] for a,b in zip(drawn,drawn[1:])))
            all_lines.update(msg for who,msg in drawn)
        self.assertGreaterEqual(len(all_lines),160)

    def test_sides(self):
        for hz in (30,60,144):
            b = batch.Batch(10)
            p = b.peppers[0]
            for i in range(330*hz):
                if i == 165*hz:
                    self.assertFalse(b.take(0))
                    p.side = 1
                b.roast(1/hz,2)
            for heat in p.heat:
                self.assertAlmostEqual(heat,165*b.rates[0])
            self.assertTrue(b.take(0))
            before = list(p.heat)
            b.roast(10,2)
            self.assertEqual(before,p.heat)
            self.assertEqual(b.peppers[2].heat,[0,0])
            b.peppers[1].heat = [.6999,.9]
            self.assertFalse(b.take(1))
            b.peppers[1].heat[0] = .7
            self.assertTrue(b.take(1))

    def test_orbit(self):
        from sandboxes.activities.ajvar import table
        for pitch in (-40,0,45):
            for yaw in (-50,0,50):
                view = table.Orbit()
                view.move(pitch,yaw)
                b = batch.Batch(3)
                for i,(x,z,_) in enumerate(table.ROAST):
                    cursor = view.screen(x,z)
                    self.assertEqual(table.pepper_pick(b,*view.plane(*cursor)),i)

    def test_peel(self):
        from sandboxes.activities.ajvar import table
        for seed in range(12):
            b = batch.Batch.fixture(seed,1)
            for p in b.peppers:
                p.angle = math.pi
                self.assertTrue(all(k=='patch' for k,*_ in table.peel_targets(p)))
                p.angle = 0
                for _ in range(2):
                    for k,i,x,y in list(table.peel_targets(p)):
                        hit = table.pick_piece(p,x,y)
                        if hit:
                            kind,j = hit[:2]
                            if kind=='patch':
                                p.removed.add(j)
                            elif kind=='core':
                                p.core=True
                            else:
                                p.picked.add(j)
                    p.angle += math.pi
                self.assertTrue(p.ready)
                self.assertEqual(b.advance_pepper(),p is b.peppers[-1])
            b.sweep(50)
            self.assertEqual(b.turns,0)
            b.fed = 1
            b.sweep(math.tau)
            self.assertAlmostEqual(b.turns,1/6)
            b.sweep(math.tau*5)
            self.assertEqual(b.turns,1)

    def test_heat(self):
        for hz in (20,60):
            b = batch.Batch(10)
            b.pot.add(-.45,0,.45)
            self.assertGreater(b.pot.oil[28,14],b.pot.oil[28,40])
            drops=b.pot.drops.copy()
            for i in range(90*hz):
                if b.temp<62 and b.fuel<=.1:
                    b.fuel += 13.5
                t = 3*i/hz
                b.cook(1/hz,(.72*math.cos(t),.72*math.sin(t)))
                if b.cooked==1:
                    break
            self.assertTrue((drops!=b.pot.drops).any())
            self.assertGreater(i,42*hz)
            self.assertEqual((b.cooked,b.ruined),(1,""))
            self.assertGreaterEqual(b.pot.uniformity,.78)
        for oil in ((0.,0.),None):
            b = batch.Batch(1)
            b.fuel = 30
            for _ in range(650):
                b.cook(.05,None,oil)
            if oil is None:
                self.assertFalse(b.ruined)
                self.assertEqual(b.brown,100)
                continue
            self.assertTrue(b.ruined)
            before = vars(b).copy()
            b.cook(.5)
            self.assertEqual(vars(b),before)

    def test_partial_batch(self):
        b=batch.Batch.fixture(5,1)
        for p in b.peppers:
            p.patches=[(.5,0,.5),(.5,0,.5)]
            p.core=True
            self.assertFalse(p.ready)
            p.removed.add(0)
            self.assertEqual(p.clean,.5)
            self.assertTrue(p.ready)
            p.heat=[1.6,1.6]
            b.advance_pepper()
        self.assertEqual((b.flakes,b.brown),(50,100))
        self.assertGreater(b.pits,0)
        self.assertFalse(b.ruined)
        self.assertLess(b.quality,50)
        data={}
        jar=shelf.seal(data,["Тура","Леб",0,0],b.quality,5,0,"test")
        jar.update(flakes=b.flakes,pits=b.pits,brown=b.brown)
        saved=shelf.snapshot(data)
        self.assertEqual(saved,data)
        self.assertIn("загорел",shelf.use(saved,jar["id"],"eat",None,"test"))

    def test_ladle(self):
        for duration in (.12,1.8):
            b = batch.Batch.fixture(5,4)
            for i in range(240):
                f = max(0.,min(1.,(i/60-1)/duration))
                b.transfer(1/60,(-207+371*f,57+199*f),i<184,i/60)
            self.assertAlmostEqual(b.fill+b.spill+b.pot.liquid+b.ladle,1.65)
            if duration<1:
                self.assertGreater(b.spill,.03)
            else:
                self.assertAlmostEqual(b.fill,.29)

    def test_slot(self):
        self.assertEqual(shelf.snapshot(None),{})
        self.assertFalse(shelf.valid({"jars":[{}]}))
        sim = SimpleNamespace(walker=SimpleNamespace(health=90),focus=lambda:(0,0),award=lambda *a,**kw: 100)
        data = {}
        ids = [shelf.seal(data,["Ајвар","Ш",199,2],80,3,1,"а")["id"] for _ in range(3)]
        self.assertEqual(len(set(ids)),3)
        slot = shelf.snapshot(data)
        for action,ident in zip(("gift","eat","sell"),ids):
            self.assertTrue(shelf.use(data,ident,action,sim,"а"))
            self.assertFalse(shelf.use(data,ident,action,sim,"а"))
        self.assertEqual(len(slot["jars"]),3)
        self.assertEqual(sim.walker.health,100)
        self.assertEqual(data["gifts"],{"а":1})

    def test_prints(self):
        import hashlib
        from sandboxes.activities.ajvar.art import label
        self.assertEqual(len({hashlib.sha1(label("Ѓорѓи","Ќе печеме",i,0).tobytes()).digest()
                              for i in range(208)}),208)


if __name__=="__main__":
    if "--render" in sys.argv:
        sys.argv.remove("--render")
        from test_ajvar_ui import render
        render()
    unittest.main()
