"""Manual wash regression checks. Run from the repository root."""
from pathlib import Path
import math
import sys
from types import SimpleNamespace as NS
import unittest
from unittest.mock import patch

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import carwash
import stations
import wanted
from washlots import LOTS

rl = carwash.rl


class Washing(unittest.TestCase):
    @unittest.skipUnless(Path("data/cache/world/manifest.json").exists(), "requires full city")
    def test_drive_in(self):
        import actors
        import world
        city = world.World("data/cache/world")
        self.assertEqual(len(city.wash_bays), len(LOTS))
        for name,(x,z,a) in city.wash_bays.items():
            c,s = math.cos(a),math.sin(a)

            def clear(offset):
                for step in range(-16,6):
                    u,v = x+step*.5*c-offset*s,z+step*.5*s+offset*c
                    car = actors.Body(u,v,a)
                    car.az = city.ground_y(u,v)
                    actors.collide_static(car,city)
                    if math.hypot(u-car.x,v-car.y) > .01 or city.wet(u,v,car.az):
                        return False
                return True

            self.assertTrue(any(clear(d) for d in (0,-1,1,-1.5,1.5)),name)

    def test_sites_and_activation(self):
        bays = {i: row[:3] for i,row in enumerate(LOTS)}
        self.assertGreaterEqual(len(set(bays.values())),50)
        sim = NS(w=NS(wash_bays=bays,edges=[]),mode="car",wash_enabled=True,
                 car=NS(kind=0,alive=True,speed=0))
        service = stations.Stations(sim)
        for x,z,_ in bays.values():
            sim.car.x,sim.car.y = x,z
            service.manual = False
            service.update(.01,dict(buy=2))
            self.assertTrue(service.manual)
        sim.car.speed = 8
        service.manual = False
        service.update(.01,dict(buy=2))
        self.assertFalse(service.manual)

    def test_foam_and_water(self):
        coat = carwash.Coating(np.array([[0,.3,.8],[0,.3,-.8],[0,1.3,0]]))
        hit = rl.Vector3(0,.3,.8)
        coat.spray(hit,False,.1)
        self.assertAlmostEqual(coat.dirt[24,4,36],.9,places=5)
        coat.spray(hit,True,.1)
        coat.spray(hit,False,.1)
        self.assertAlmostEqual(coat.dirt[24,4,36],.6,places=5)
        self.assertEqual(coat.dirt[8,4,36],1)
        coat.spray(hit,False,.3)
        self.assertFalse(coat.foam[24,4,36])

    def test_all_hero_poses(self):
        import characters
        for hero in range(len(characters.LIKOVI)):
            samples = []
            for h in (.35,1.05,1.52):
                arrays,grip = carwash.wash_finish.polish_pose(hero,(.37,h,.48),h,1.,.4)
                self.assertTrue(np.isfinite(arrays[0]).all())
                samples.append((len(arrays[0]),grip[0][1]))
            self.assertEqual(len(set(n for n,_ in samples)),1)
            self.assertGreater(samples[-1][1],samples[0][1]+.3)

    def test_narrow_rinse_and_displaced_foam(self):
        coat = carwash.Coating(np.array([[0,.3,.8],[.45,.3,.8],[0,1.3,0]]))
        point = rl.Vector3(.05,.35,.85)
        coat.spray(point,True,.1)
        self.assertEqual(coat.foam[24,4,40],0)
        coat.spray(point,False,.1)
        self.assertGreater(coat.stripped,0)
        self.assertEqual(coat.dirt[24,4,40],1)
        flow = carwash.wash_flow.Spray()
        flow.step(.05,point,rl.Vector3(0,0,1),True,False,None,2.)
        self.assertTrue((flow.soap>.5).any())
        for _ in range(25):
            flow.step(.05,None,None,False,False,None)
        self.assertGreater(flow.floor.damp.sum(),0)
        self.assertGreater(flow.floor.depth[:,:,1].sum(),0)

    def test_title_picker(self):
        from sandboxes.activities import carwash as picker
        self.assertEqual(picker.matches("")[:2],[0,1])
        self.assertTrue(set(picker.V.CAR_KINDS).issubset(picker.CARS))
        self.assertEqual(len(set(picker.CARS)),len(picker.CARS))
        self.assertIn(3,picker.matches("нива"))
        self.assertIn(3,picker.matches("niva"))
        self.assertEqual(picker.matches("no-such-car"),[])
        scene = picker.Scene.__new__(picker.Scene)
        scene.cars,scene.query = picker.CARS,""
        scene.index = scene.scroll = scene.offset = scene.tint = 0
        with patch.object(picker,"rl") as inputs:
            inputs.get_char_pressed.return_value = 0
            inputs.get_mouse_wheel_move.return_value = -1
            inputs.is_key_pressed.return_value = inputs.is_key_pressed_repeat.return_value = False
            scene.filter(NS(click=False),.016)
            self.assertGreater(scene.scroll,0)
            self.assertLess(scene.scroll,3)
            inputs.get_mouse_wheel_move.return_value = 0
            for _ in range(40):
                scene.filter(NS(click=False),.016)
            self.assertEqual(next(scene.visible_rows()),(3,170))
        scene.cars,scene.index = [0,3],1
        for scene.finish,palette in enumerate(picker.carpaint.PALETTES):
            for scene.tint,rgb in enumerate(palette):
                car = scene.car()
                self.assertEqual(car.kind,3)
                self.assertEqual(picker.carpaint.resolve(car.kind,car.color)[2],rgb)

    def test_entry_paint_and_make(self):
        for kind,color in ((0,-1),(0,5),(3,5),(3,2)):
            car = NS(kind=kind,color=color,dents=[],burn=1.5)
            with carwash.gl3d.carmesh.detail("max"):
                road = carwash.gl3d.car_arrays(kind,color,[],.125,player=color<0)
            for received,expected in zip(carwash.vehicle_arrays(car),road):
                np.testing.assert_array_equal(received,expected)

    def test_underbody(self):
        for kind in (0,1,3,142):
            for separate in (True,False):
                pos,uv,col = carwash.gl3d.car_arrays(kind,1,steer_wheels=separate)
                liner = (uv[:,0]==0)&(uv[:,1]==-1)
                self.assertTrue(liner.any())
                self.assertTrue((col[liner,:3]<=10).all())
                self.assertTrue((col[liner,3]==255).all())
                self.assertGreater(pos[liner,1].min(),0)
                for x,r,z in carwash.gl3d.carmesh.axle_spots(carwash.gl3d.V.IDS[kind]):
                    self.assertTrue((pos[liner,1][abs(pos[liner,0]-x)<.05]>2*r).any())

    def test_wax_requires_clean_dry_strokes(self):
        points = np.array([[0,.3,.8],[0,.3,-.8],[0,1.3,0]])
        coat = carwash.Coating(points)
        work = carwash.wash_finish.Finish(coat,points,np.ones((3,2)))
        panel = (24,4,36)
        p = rl.Vector3(.05,.35,.85)
        normal = rl.Vector3(0,0,1)
        def pass_over(wax):
            work.lift()
            for x in (-.15,-.05,.05,.15,.25):
                work.stroke(rl.Vector3(x,.35,.85),normal,True,wax,.05)
        pass_over(True)
        self.assertEqual(work.film[panel],0)
        coat.dirt.fill(0)
        coat.wet.fill(.5)
        pass_over(True)
        self.assertEqual(work.film[panel],0)
        work.stroke(p,normal,False,False,.02)
        for _ in range(20):
            work.stroke(p,normal,True,False,.02)
        self.assertEqual(coat.wet[panel],.5)
        pass_over(False)
        self.assertEqual(coat.wet[panel],0)
        self.assertGreater(work.load,0)
        pass_over(True)
        self.assertLess(work.film[panel],0)
        pass_over(False)
        pass_over(False)
        self.assertEqual(work.film[panel],1)
        self.assertEqual(work.film[8,4,36],0)
        self.assertGreater(work.coverage,0)
        work.encode()
        self.assertEqual(coat.pixels[panel][3],255)

    def test_release_and_drain(self):
        coat = carwash.Coating(np.array([[0,.3,.8],[0,.2,.8],[0,.1,.8]]))
        coat.foam[24,4,36] = 1.6
        coat.advance(.05)
        self.assertGreater(coat.foam[24,3,36],0)
        flow = carwash.wash_flow.Spray()
        flow.rng = np.random.default_rng(42)
        for _ in range(120):
            flow.step(.05,None,None,False,False,coat.advance(.05))
        self.assertGreater(flow.floor.depth[:,:,1].sum(),0)
        flow.floor.land([[0,0,1.6]],[[1.,1.]])
        before = flow.floor.depth.sum()
        flow.floor.step(.1)
        self.assertGreater(flow.floor.drain,0)
        self.assertLess(flow.floor.depth.sum(),before)
        self.assertGreaterEqual(flow.floor.depth.min(),0)

    def test_audio_transitions(self):
        audio = carwash.wash_audio.BayAudio(0)
        audio.loops = {k:(k,0.) for k in ("pump","jet","foam","splash","drain")}
        with patch.object(carwash.wash_audio,"rl"), patch.object(audio,"cue") as cue:
            audio.cues["drips"] = None
            audio.update(.1,True,True,True,0,0)
            self.assertGreater(audio.loops["foam"][1],audio.loops["jet"][1])
            audio.update(.1,True,False,True,0,0)
            self.assertGreater(audio.loops["jet"][1],audio.loops["foam"][1])
            audio.update(.1,False,False,False,0,1.)
            self.assertGreater(audio.loops["drain"][1],audio.loops["jet"][1])
            self.assertEqual([x.args[0] for x in cue.call_args_list],["click","release","drips"])

    def test_star(self):
        police = wanted.Wanted.__new__(wanted.Wanted)
        police.level = 3
        police.wash_car()
        self.assertEqual((police.level,wanted.level_of(police.heat)),(2,2))
        police.level = 1
        with patch.object(police,"clear") as clear:
            police.wash_car()
            clear.assert_called_once_with("wash")

    def test_session(self):
        rl.set_config_flags(rl.FLAG_WINDOW_HIDDEN)
        rl.init_window(800,500,"Wash test")
        self.addCleanup(rl.close_window)
        sim = NS(lik=0,money=149,car=NS(kind=0,color=-1,dents=[],burn=0.),wanted=NS(level=2))
        wash = carwash.Wash(sim)
        self.addCleanup(wash.close)

        def frame(key,dt):
            with patch.object(rl,"is_key_pressed",side_effect=lambda k:k==key), patch.object(carwash.font,"draw_text"):
                rl.begin_drawing()
                try:
                    return wash.frame(800,500,dt)
                finally:
                    rl.end_drawing()

        frame(rl.KEY_ONE,.01)
        self.assertIsNone(wash.left)
        sim.money = 200
        frame(rl.KEY_ONE,.01)
        self.assertEqual((sim.money,wash.left),(50,45))
        self.assertFalse(frame(rl.KEY_ESCAPE,.01))
        self.assertEqual(sim.money,50)
        frame(None,46)
        self.assertEqual(wash.left,0)
        self.assertEqual(sim.wanted.level,2)
        wash.result = ""
        wash.left = 1
        wash.score = .95
        with patch.object(sim.wanted,"wash_car",create=True) as reward:
            frame(None,.02)
            frame(None,.02)
            self.assertTrue(wash.complete)
            self.assertTrue(frame(None,200))
            self.assertTrue(frame(rl.KEY_SPACE,.02))
            self.assertTrue(wash.inspect)
            self.assertTrue(frame(rl.KEY_SPACE,.02))
            self.assertFalse(wash.inspect)
            with patch.object(rl,"get_mouse_position",return_value=rl.Vector2(400,250)), \
                 patch.object(rl,"is_mouse_button_down",side_effect=lambda b:b==0), \
                 patch.object(wash.coat,"spray",return_value=1.) as rinse:
                self.assertTrue(frame(None,.05))
                rinse.assert_called_once()
            self.assertEqual(wash.score,1.)
            self.assertTrue(frame(None,200))
            self.assertFalse(frame(rl.KEY_ESCAPE,.01))
            reward.assert_called_once()


if __name__ == "__main__":
    unittest.main()
