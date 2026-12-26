"""Hidden GL pass driven by tools/test_ajvar.py --render."""
from pathlib import Path
import math
import tempfile
from unittest.mock import patch

import pyray as rl
from PIL import Image
import font
from sandboxes.runtime import manager
from sandboxes.activities.ajvar import art, scene


def render():
    rl.set_config_flags(rl.FLAG_WINDOW_HIDDEN)
    rl.init_window(960,540,"Ajvar smoke test")
    rl.set_exit_key(0)
    font.load()
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        g = scene.Scene(None,{}, "test", 4)

        def frame(x=0,y=0,click=False,down=False,press=None,dt=.016):
            u = manager.Canvas()
            u.x,u.y,u.click,u.down = x,y,click,down or click
            rl.begin_drawing()
            rl.begin_mode_2d(u.camera)
            try:
                with patch.object(scene,"key",lambda k: k==press):
                    return g.frame(u,dt)
            finally:
                rl.end_mode_2d()
                rl.end_drawing()

        try:
            frame(932,450,True)
            assert g.started
            g.batch.roast(9.)
            for i in range(5):
                frame(140+i*150,349,True)
            g.batch.roast(9.)
            for i in range(5):
                frame(140+i*150,349,press=rl.KEY_SPACE)
            frame(950,540,True)
            assert g.stage==1
            for _ in range(5):
                for i in range(3):
                    frame(384+57*i,261+36*(i%2),True)
                for side in range(2):
                    frame(410,170,True)
                    frame(410,572,down=True)
                    frame(920,464,True)
                frame(952,542,True)
            assert g.stage==2
            for i in range(5):
                frame(140,206+78*i,True)
                frame(410,190)
            for i in range(41):
                frame(660+120*math.cos(.85*i),350+120*math.sin(.85*i),down=True)
            frame(970,550,True)
            assert g.stage==3
            frame(924,327,True)
            for _ in range(38):
                frame(1110,327,down=True,dt=.075)
            for i in range(450):
                if g.batch.temp<62 and g.batch.fuel<.1:
                    frame(927,327,True)
                frame(440+90*math.cos(i*.5),369+90*math.sin(i*.5),down=True,dt=.075)
                if g.stage==4:
                    break
            assert g.stage==4, vars(g.batch)
            for i in range(37):
                frame(440,240,down=True,dt=.075)
            frame(917,541,True)
            assert g.stage==5
            frame(930,219,True)
            frame(press=rl.KEY_DELETE)
            with patch.object(rl,"get_char_pressed",side_effect=[ord(c) for c in "Ѓорѓи"]+[0]):
                frame()
            assert g.design[0]=="Ѓорѓи"
            frame(1182,341,True)
            frame()
            with patch.object(art,"ROOT",root):
                frame(930,535,True)
            assert g.stage==6 and len(g.data["jars"])==1
            out = list(root.rglob("*.png"))
            assert len(out)==1
            with Image.open(out[0]) as im:
                assert im.size==(2400,1500)
            frame(940,374,True)
            assert not g.data["jars"] and g.data["gifts"]["test"]==1
            frame(press=rl.KEY_F4)
            for _ in range(72):
                frame(1110,327,down=True,dt=.075)
            assert g.batch.ruined and g.data["spoiled"]==1
            frame(950,555,True)
            assert g.stage==0 and not g.batch.ruined
            frame(press=rl.KEY_F7)
            assert g.batch.seed==6
            frame(press=rl.KEY_F8)
            frame(press=rl.KEY_F9)
            assert g.debug and g.speed==.25
            frame(press=rl.KEY_F10)
            assert g.batch.seed==6 and not g.started
            for stage in range(6):
                frame(press=rl.KEY_F1+stage)
                assert g.stage==stage
                g.started = True
                frame(press=rl.KEY_ESCAPE)
                assert g.confirm
                assert not frame(press=rl.KEY_Y)
        finally:
            g.close()
        # Navigate the real title before a city exists. Escape all the way back.
        import menu
        from types import SimpleNamespace
        times = iter(range(100,300))
        presses = iter([rl.KEY_DOWN,rl.KEY_DOWN,rl.KEY_ENTER,rl.KEY_ENTER,rl.KEY_ENTER,
                        None,rl.KEY_ESCAPE,rl.KEY_ESCAPE])
        pressed = None

        def closed():
            nonlocal pressed
            pressed = next(presses,-1)
            return pressed == -1

        def key(k):
            return k == pressed

        with patch.dict(menu.WORLD,built=False), patch.object(menu,"_latest_save",return_value=None), \
             patch.object(menu,"time",SimpleNamespace(time=lambda: next(times))), \
             patch.object(rl,"is_key_pressed",key), patch.object(scene,"key",key), \
             patch.object(rl,"window_should_close",closed), \
             patch.object(scene,"Scene",wraps=scene.Scene) as launch, \
             patch.object(manager,"panel",wraps=manager.panel) as panel:
            assert menu.title_menu()=="quit"
            assert launch.call_count==1 and panel.call_count==3
        with patch.object(art,"label",side_effect=OSError("missing font")), \
             patch.object(manager.traceback,"print_exc"), \
             patch.object(rl,"window_should_close",side_effect=[False,True]), \
             patch.object(manager,"panel",wraps=manager.panel) as panel:
            assert not manager.run("ajvar")
            assert panel.call_args.args[1]
    rl.close_window()
    print("Verified GL loop, QC entry, six cancellation paths, Cyrillic export and gift.")
