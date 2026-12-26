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

    def test_sides(self):
        for hz in (30,60,144):
            b = batch.Batch(10)
            for i in range(16*hz):
                if i==8*hz:
                    b.side[0] = 1
                b.roast(1/hz,2)
            self.assertAlmostEqual(b.heat[0][0],8*b.rates[0])
            self.assertAlmostEqual(b.heat[0][1],8*b.rates[0])
            self.assertFalse(b.take(1))
            self.assertTrue(b.take(0))
            before = list(b.heat[0])
            b.roast(10,2)
            self.assertEqual(before,b.heat[0])
            self.assertEqual(b.heat[2],[0,0])

    def test_peel(self):
        b = batch.Batch(1)
        for side in range(2):
            b.face = side
            for strip in range(12):
                if strip != 3:
                    b.peel(strip)
        self.assertLess(b.clean,.9)
        self.assertFalse(b.advance_pepper())
        b.peel(3)
        self.assertGreaterEqual(b.clean,.9)
        b.advance_pepper()
        self.assertEqual(b.pepper,0)
        b.seeds = 0
        b.advance_pepper()
        self.assertEqual((b.pepper,b.face,b.seeds),(1,0,7))
        b.sweep(50,True)
        self.assertEqual(b.turns,0)
        b.fed = 1
        b.sweep(math.tau,True)
        self.assertEqual(b.turns,1)

    def test_heat(self):
        b = batch.Batch(10)
        b.oil, b.temp = .78, 70.
        for _ in range(60):
            b.sweep(.2,False)
            b.cook(.05)
        self.assertGreater(b.cooked,0)
        for hz in (30,144):
            b = batch.Batch(1)
            for i in range(hz*45):
                if b.temp<62 and b.fuel<=.1:
                    b.fuel += 4.5
                b.sweep(3/hz,False)
                b.cook(1/hz,b.oil<.45)
                if i==0:
                    self.assertLess(b.temp,44)
                if b.cooked==1:
                    break
            self.assertEqual((b.cooked,b.ruined),(1,""))
        for oil in (True,False):
            b = batch.Batch(1)
            b.fuel = 30
            for _ in range(180):
                b.cook(.05,oil)
            self.assertTrue(b.ruined)
            before = vars(b).copy()
            b.cook(.5)
            self.assertEqual(vars(b),before)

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
                              for i in range(200)}),200)


if __name__=="__main__":
    if "--render" in sys.argv:
        sys.argv.remove("--render")
        from test_ajvar_ui import render
        render()
    unittest.main()
