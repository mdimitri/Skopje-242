"""Walking interaction and settings regressions. Use --render for a hidden raylib pixel check."""
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace as NS
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import actors
import menu
import pyray as rl
import settings
import walk_crosshair as marker


def check():
    with tempfile.TemporaryDirectory() as tmp, patch.object(settings, "PATH", str(Path(tmp) / "settings.json")):
        cfg = settings.Settings()
        assert cfg["walk_crosshair"] == 1
        for value in (0, 1, 2, 3, 4, 99, -1):
            cfg["walk_crosshair"] = value
            cfg.save()
            assert settings.Settings()["walk_crosshair"] == (value if 0 <= value <= 4 else 1)
        for paused in (False, True):
            assert [(tab, r.options) for tab, r in menu._rows(paused) if r.key == "walk_crosshair"] == [
                (1, settings.WALK_CROSSHAIRS)]

    cam = NS(position=NS(x=0, y=1, z=-4), target=NS(x=0, y=1, z=2))
    assert marker.aimed(cam, 0, 2, 0)
    assert not marker.aimed(cam, 2, 2, 0)
    assert not marker.aimed(cam, 0, -6, 0)
    assert not marker.aimed(cam, 0, 2, 4)
    sim = actors.Sim.__new__(actors.Sim)
    sim.walker = actors.Walker(0, 0, 0)
    sim.w = NS(ground_y=lambda x, z: 0.)
    sim.client = False
    sim.missions = NS(enabled=False, active=None)
    sim.ajvar = sim.mowing = None
    sim.esc_prompt = ""
    sim.npc_life = True
    sim.kiosks, sim.bodies = [], []
    sim.trains, sim.traffic, sim.peds = NS(trains=[]), NS(cars=[]), NS(list=[])
    shop, gtc = NS(cur=None), NS(enabled=False)

    def yellow():
        return marker.interactive(sim, cam, shop, gtc, "[F]")

    assert not yellow()
    shop.cur = (0, 2, "cafe", "test")
    assert yellow()
    shop.cur = None
    sim.peds.list.append(NS(mode="walk", x=0, y=2, encounter=0., arch=0, work_role=None))
    assert yellow()
    sim.peds.list[0].x = 2
    assert not yellow()
    sim.peds.list.clear()
    car = actors.Body(0, 2, 0)
    sim.bodies.append(car)
    assert yellow()
    car.locked = True
    assert not yellow()
    train = NS(v=0., wait=5., last_stop=0, s=0., d=1, line=NS(at=lambda s: (0, 2, 0, 0)))
    sim.trains.trains.append(train)
    sim.mode, sim.train_ride, sim.money = "foot", None, 100
    sim.ev = lambda *args, **kwargs: None
    assert yellow() and sim.money == 100
    assert sim.try_enter() and sim.train_ride is train and sim.money == 60


def render():
    rl.set_config_flags(rl.FLAG_WINDOW_HIDDEN)
    rl.init_window(320, 180, "Crosshair test")
    target = rl.load_render_texture(320, 180)
    try:
        for style in range(1, 5):
            for active in (False, True):
                rl.begin_texture_mode(target)
                rl.clear_background(rl.BLACK)
                marker.draw(style, 320, 180, active)
                rl.end_texture_mode()
                image = rl.load_image_from_texture(target.texture)
                pixels = [rl.get_image_color(image, x, y) for x in range(148, 173) for y in range(78, 103)]
                rl.unload_image(image)
                ink = [c for c in pixels if c.r > 150]
                assert ink and all((c.b < 100) == active for c in ink), (style, active, len(ink))
                assert all(3 < i % 25 < 21 and 3 < i // 25 < 21 for i, c in enumerate(pixels) if c.r > 150)
            for quarter in range(5):
                rl.begin_texture_mode(target)
                rl.clear_background(rl.BLACK)
                marker.draw(style, 320, 180, True, quarter/4)
                rl.end_texture_mode()
                image = rl.load_image_from_texture(target.texture)
                # Render textures read back upside down. Sample clockwise from the top right.
                r = (6, 7, 7, 10)[style-1]
                samples = [rl.get_image_color(image, 160+dx, 90+dy).r > 150
                           for dx, dy in ((r,r), (r,-r-1), (-r-1,-r-1), (-r-1,r))]
                rl.unload_image(image)
                assert samples == [i < quarter for i in range(4)], (style, quarter, samples)
    finally:
        rl.unload_render_texture(target)
        rl.close_window()


if __name__ == "__main__":
    check()
    if "--render" in sys.argv:
        render()
    print("Walking crosshair OK")
