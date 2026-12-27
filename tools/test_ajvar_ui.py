"""Hidden GL pass driven by tools/test_ajvar.py --render."""
from pathlib import Path
import math
import tempfile
from unittest.mock import patch

import pyray as rl
from PIL import Image
import font
import maplegend
from sandboxes.runtime import manager
from sandboxes.activities.ajvar import art, scene


def render():
    rl.set_config_flags(rl.FLAG_WINDOW_HIDDEN)
    rl.init_window(960,540,"Ajvar smoke test")
    rl.set_exit_key(0)
    font.load()
    site=[("ajvar",10,20,"",None,0.)]
    for big in (False,True):
        with patch.object(maplegend,"_icon") as marker:
            maplegend.draw(site,lambda x,y:(x,y),big,ajvar_open=False)
            marker.assert_not_called()
            maplegend.draw(site,lambda x,y:(x,y),big,ajvar_open=True)
            marker.assert_called_once_with("ajvar",10,20,7 if big else 5)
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

        def work(x,y,*args,**kwargs):
            sx,sy = g.orbit.screen(x,y) if g.stage==0 else scene.table.screen(7 if g.eating else g.stage,x,y)
            return frame(40+sx,119+sy,*args,**kwargs)

        try:
            frame(932,450,True)
            assert not g.started
            door=g.orbit.screen(0,245,-97)
            logs=g.orbit.screen(-365,95,-185)
            lid=g.orbit.screen(-133,288,-97)
            for target,expected in [(door,1),(logs,1),(door,2),(door,3),(lid,0)]:
                for _ in range(10):
                    frame(dt=.075)
                frame(40+target[0],119+target[1],True)
                assert g.started and g.carrying==(target==logs)
                assert g.door==expected and not g.fired
                assert not any(sum(p.heat) for p in g.batch.peppers)
            for _ in range(12):
                frame(dt=.075)
            assert g.fired and not g.tending
            assert g.logs==1
            peppers=g.batch.peppers
            work(*scene.table.ROAST[0][:2],True)
            work(*scene.table.ROAST[0][:2],down=True)
            assert g.lift==0 and peppers[0].lift>0 and not peppers[0].side
            work(*scene.table.ROAST[0][:2])
            assert g.lift==-1 and peppers[0].slot==0 and not peppers[0].off
            for src,dst in ((0,2),(2,0)):
                work(*scene.table.ROAST[src][:2],True)
                work(*scene.table.ROAST[dst][:2],down=True)
                assert g.swap is peppers[2]
                work(*scene.table.ROAST[dst][:2])
                assert peppers[0].slot==dst and peppers[2].slot==src
            g.batch.roast(55.)
            assert peppers[2].heat[0]>max(p.heat[0] for p in peppers if p.slot!=2)
            assert all(p.heat[p.side]<.8 for p in g.batch.peppers)
            work(*scene.table.ROAST[0][:2],True)
            assert g.lift==0 and g.batch.peppers[0].side==0
            px,py=g.orbit.screen(*scene.table.BASIN)
            frame(40+px,119+py,down=True)
            frame(40+px,119+py)
            assert not g.batch.peppers[0].off and g.lift==-1
            g.orbit.move(7,15)
            g.batch.roast(110.)
            frame()
            assert g.tending and not g.fired and g.orbit.yaw==0
            paused=[p.heat[:] for p in g.batch.peppers]
            for target,expected in [(door,1),(logs,1),(door,3),(lid,0)]:
                frame(40+target[0],119+target[1],True)
                assert g.door==expected
                for _ in range(10):
                    frame(dt=.075)
                if expected:
                    assert [p.heat for p in g.batch.peppers]==paused
            assert g.fired and not g.tending and g.logs==2 and g.orbit.yaw==15
            with patch.object(rl,"is_mouse_button_pressed",side_effect=lambda n:n==1):
                for x,y,_ in scene.table.ROAST:
                    work(x,y)
            assert all(p.side==1 for p in g.batch.peppers)
            g.batch.roast(165.)
            px,py=g.orbit.screen(*scene.table.BASIN)
            work(*scene.table.ROAST[0][:2],True)
            frame(40+g.anchor[0]-60,119+g.anchor[1],down=True)
            assert g.carried[0]<scene.table.ROAST[0][0]
            frame()
            assert not g.batch.peppers[0].off and g.lift==-1
            work(*scene.table.ROAST[0][:2],True)
            frame(40+px,119+py,down=True)
            assert g.over_pan and g.carried==scene.table.BASIN[:2]
            frame(40+px,119+py)
            assert g.batch.peppers[0].off and g.batch.peppers[0].fall==1.
            for _ in range(7):
                frame(dt=.075)
            assert not g.batch.peppers[0].fall
            for x,y,_ in scene.table.ROAST[1:]:
                work(x,y,press=rl.KEY_SPACE)
            frame(950,540,True)
            assert g.stage==1
            for p in g.batch.peppers:
                for side in range(2):
                    for _,_,x,y in list(scene.table.peel_targets(p)):
                        work(x,y,True)
                    if not side:
                        frame(920,464,True,dt=.075)
                assert p.ready
                frame(952,542,True)
            assert g.stage==2
            work(*scene.table.FEED[0],True)
            work(588,369)
            assert 0 in g.fallen and not g.batch.fed
            for x,y in g.feed:
                work(x,y,True)
                work(*scene.table.MOUTH)
            for i in range(226):
                work(616+205*math.cos(.85*i),220+205*math.sin(.85*i),down=True)
            frame(970,550,True)
            assert g.stage==3
            work(394,446,True)
            for _ in range(5):
                frame(dt=.075)
            assert g.door==1 and not g.batch.fuel and g.tending and g.rest==1.
            work(400,200,down=True,dt=.05)
            assert not g.batch.stir and g.batch.pot.tip is None
            work(107,380,True)
            assert g.carrying
            work(394,446,True)
            for _ in range(10):
                frame(dt=.075)
            assert g.door==3 and not g.batch.fuel and g.tending
            sx,sy=g.orbit.screen(-133*.83,288*.83,-16-97*.83)
            work(sx,sy,True)
            for _ in range(7):
                frame(dt=.075)
            assert g.door==0 and 13<g.batch.fuel<13.5
            for _ in range(7):
                frame(dt=.075)
            assert not g.tending and g.rest==0.
            frame(1110,327,down=True,dt=.075)
            assert g.batch.pot.amount>0
            work(128,94,down=True)
            assert g.mixing
            work(*g.orbit.screen(0,0,87),down=True)
            frame(870,242,down=True)
            assert g.mixing and g.batch.pot.tip is not None
            frame()
            assert not g.mixing
            b=g.batch
            b.pot.add(.1,.2,.44)
            for i in range(1800):
                if b.temp<62 and b.fuel<.1:
                    b.fuel+=13.5
                b.cook(.05,(.67*math.cos(i*.16),.67*math.sin(i*.16)))
                if b.cooked==1:
                    break
            frame()
            assert g.stage==4
            jar=g.orbit.screen(164,256,88)
            for j in range(4):
                pot=g.orbit.screen(-207,57,scene.table.landing_height(200,b))
                for i in range(43):
                    f=min(1.,max(0.,(i-17)/22))
                    x,y=[a+(d-a)*f for a,d in zip(pot,jar)]
                    frame(40+x,119+y,down=True,dt=.075)
                assert b.on_jar and b.ladle>.23
                frame(40+jar[0],119+jar[1],dt=.075)
                assert b.pouring
                for i in range(10):
                    frame(42,120,dt=.075)
                assert not b.pouring and not b.ladle and b.fill>=min(.99,.23*(j+1))
            assert b.fill>=.9
            frame(917,541,True)
            assert g.stage==4 and g.wiping
            frame(917,541,True)
            assert g.stage==4
            for lap in range(4):
                for i,(x,y,z) in scene.table.rim_spots():
                    sx,sy=g.orbit.screen(x,z,y)
                    frame(40+sx,119+sy,down=True)
                if lap==0:
                    assert g.rim
            assert not g.rim
            frame(917,541,True)
            assert g.stage==5
            frame(438,362,True)
            frame(569,425,down=True)
            assert g.rotation>1 and g.tilt>.3
            frame()
            assert g.grab is None
            frame(930,219,True)
            frame(press=rl.KEY_DELETE)
            with patch.object(rl,"get_char_pressed",side_effect=[ord(c) for c in "Ѓорѓи"]+[0]):
                frame()
            assert g.design[0]=="Ѓорѓи"
            frame(992,326,True)
            assert g.album
            frame(1072,339,True)
            frame(258,175,True)
            assert not g.album and g.design[2]==32
            frame(1182,341,True)
            frame()
            with patch.object(art,"ROOT",root):
                frame(930,535,True)
            assert g.stage==6 and len(g.data["jars"])==1
            assert set(g.snaps)=={0,3}
            out = list(root.rglob("*.jpg"))
            assert len(out)==1
            with Image.open(out[0]) as im:
                assert im.format=="JPEG" and im.size==(2048,2048) and g.saved[0]==out[0]
            frame(437,462,True)
            frame(359,436,down=True)
            assert g.rotation<0 and g.tilt<0
            frame()
            frame(940,323,True)
            assert g.eating and (g.who,g.msg)==("Баба","Не штеди, лебот е дебел, а ти си ми ослабел нешто!")
            frame()
            assert not hasattr(g,"guest")
            for x in range(270,530,48):
                for y in range(145,320,43):
                    work(x,y,down=True)
            for i in range(5):
                assert len(g.data["jars"])==1 and g.bites==i
                frame(931,530,True)
                for _ in range(12):
                    frame(dt=.075)
            assert not g.data["jars"] and not g.eating and g.who=="Баба"
            frame(press=rl.KEY_F6)
            with patch.object(art,"ROOT",root):
                frame(930,535,True)
            frame(940,374,True)
            assert not g.data["jars"] and g.data["gifts"]["test"]==1
            frame(press=rl.KEY_F4)
            door=g.orbit.screen(0,245*.83,-16-97*.83)
            lid=g.orbit.screen(-133*.83,288*.83,-16-97*.83)
            for target,expected in [(door,1),(logs,1),(door,2),(door,3),(lid,0)]:
                work(*target,True)
                assert g.door==expected
                for _ in range(11):
                    frame(dt=.075)
            assert g.fired
            for _ in range(158):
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
