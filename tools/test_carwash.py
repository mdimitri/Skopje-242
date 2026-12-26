"""Manual wash regression checks. Run from the repository root."""
from pathlib import Path
import math
import sys
from types import SimpleNamespace as NS
import unittest
from unittest.mock import patch

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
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
            reward.assert_called_once()


if __name__ == "__main__":
    unittest.main()
