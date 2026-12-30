"""Map coverage, crowded selection and preference round trip without a running city."""
import json
from pathlib import Path
from PIL import Image
import sys
import tempfile
from types import SimpleNamespace as NS
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT)]
import maplayers as ml
import settings
from missions.logic import Missions


def fixture():
    w = NS(hx=5500, hy=3500, parked=[], chunk=120, lawns={(1, 0): None, (0, 0): (1, 2, 4, 6, False)})
    sim = NS(w=w, missions=Missions(w), transit=NS(stops=[]), kiosks=[], bodies=[], kit=None,
             pickups=[[0, 0, "pistol", True], [0, 0, "fuel", True], [5, 6, "cash", False]],
             ajvar=NS(open=False))
    hud = NS(pois=[[10, 10, "shop", "A"]], markers=[], sites=[("ajvar", 1, 1, "", None, 0)])
    return hud, sim


def test_icons():
    quests = json.loads((ROOT / "missions/catalog.json").read_text("utf8"))
    required = set(ml.GROUPS) | {k for _, _, kinds in ml.GROUPS.values() for k in kinds}
    required.update(q["id"] for q in quests)
    required.update("v_" + vendor for vendor in ml.poi_vendors.V)
    assert len(ml.ICONS) == len(ml.ICON_KEYS)
    assert required == ml.ICONS.keys(), required ^ ml.ICONS.keys()
    with Image.open(ROOT / "assets/map_icons.png") as sheet:
        for key, (x, y, w, h) in ml.ICONS.items():
            assert x+w <= sheet.width and y+h <= sheet.height
            alpha = sheet.crop((x, y, x+w, y+h)).getchannel("A")
            assert alpha.getextrema() == (0, 255), key
            assert all(alpha.getpixel(corner) < 10 for corner in ((0,0), (0,h-1), (w-1,0), (w-1,h-1))), key


def test_layers():
    hud, sim = fixture()
    with tempfile.TemporaryDirectory() as d, patch.object(settings, "PATH", str(Path(d)/"settings.json")):
        layers = ml.Layers(settings.Settings())
        layers.prepare(hud, sim)
        assert not layers.open
        points = list(ml.live_points(hud, sim))
        assert {k for k, *_ in points} == set(sim.missions.catalog) | {"pistol", "can", "mow"}
        sim.missions.done.add("01")
        sim.ajvar.open = True
        assert {k for k, *_ in ml.live_points(hud, sim)} == (set(sim.missions.catalog)-{"01"}) | {"pistol", "can", "mow", "ajvar"}
        rect = (320, 40, 940, 600)
        with patch.object(ml.rl, "get_screen_width", return_value=1280), patch.object(ml.rl, "get_screen_height", return_value=720), \
             patch.object(ml.rl, "get_mouse_wheel_move", return_value=0), patch.object(ml.rl, "is_mouse_button_pressed", return_value=True), \
             patch.object(ml.rl, "draw_rectangle"), patch.object(ml.rl, "draw_triangle"), \
             patch.object(ml.rl, "draw_circle"), patch.object(ml.rl, "draw_circle_lines"), patch.object(ml.font, "draw_text"), patch.object(ml.font, "measure_text", return_value=10), \
             patch.object(ml.font, "fit", side_effect=lambda s,*_:s), patch.object(ml, "badge"), patch.object(ml.rl, "draw_line_ex"):
            counts = ml.Counter(p[0] for p in points)
            def click(group, x):
                row = next(i for i, (g, k, _) in enumerate(layers.rows(counts)) if g == group and k is None)
                assert layers.panel(counts, rect, NS(x=x, y=88+row*26))

            click("arms", 60)
            layers.focus = "pistol"
            click("arms", 288)
            click("quests", 288)
            assert layers.focus is None and not layers.visible("pistol")
            assert all(not k for _, k, _ in layers.rows(counts))
            layers = ml.Layers(settings.Settings())
            layers.prepare(hud, sim)
            assert layers.hidden == {"arms", "quests"} and layers.open == {"arms"}
            click("arms", 288)
            assert layers.visible("pistol") and layers.icon("pistol") == "pistol"
            click("quests", 288)
            assert not ml.Layers(settings.Settings()).hidden
            click("quests", 60)
        assert ml.Layers(settings.Settings()).open == {"arms", "quests"}
        assert len(list(layers.rows(ml.Counter(p[0] for p in points)))) == len(ml.GROUPS)+len(sim.missions.catalog)+1
        pts = [("shop", 405, 100, ""), ("pistol", 400, 100, ""), ("pistol", 430, 100, "")]
        to = lambda x, y: (x, y)
        assert layers.clusters(pts, to, rect) == {(400, 100): [pts[1], pts[0]], (430, 100): [pts[2]]}
        with (patch.object(layers, "panel", return_value=False), patch.object(ml, "live_points", return_value=pts),
              patch.object(ml.rl, "get_mouse_position", return_value=NS(x=400, y=100)),
              patch.object(ml.rl, "get_mouse_wheel_move", side_effect=[0, -1, 0]),
              patch.object(ml.rl, "draw_texture_rec") as draw, patch.object(ml.rl, "draw_circle"),
              patch.object(ml.rl, "draw_line"), patch.object(ml.font, "draw_text"),
              patch.object(ml.font, "fit", return_value="")):
            layers.static = []
            assert layers.draw(hud, sim, to, rect) == (400, 100)
            assert draw.call_args_list[0].args[1] == ml.ICONS["pistol"]
            draw.reset_mock()
            assert layers.draw(hud, sim, to, rect) == (405, 100)
            draw.reset_mock()
            layers.hidden.add("arms")
            assert layers.draw(hud, sim, to, rect) == (405, 100)
            assert all(p[0] != "pistol" for stack in layers.cells.values() for p in stack)
            layers.hidden.clear()
            assert draw.call_args_list[0].args[1] == ml.ICONS["shops"]
        layers.focus = "shop"
        assert layers.clusters(pts, to, rect) == {(405, 100): [pts[0]]}
        layers.focus = None
        layers.open.clear()
        assert len(layers.clusters(pts, to, rect)) == 1


def test_minimap():
    hud, sim = fixture()
    sim.missions.enabled = False
    sim.w.lawns.clear()
    sim.pickups = [[-150, 0, "pistol", True]]
    hud.pois = [[-150, 0, "shop", "A"], [70, 0, "shop", "B"]]
    layers = ml.Layers({"map_layers": "arms"})
    layers.prepare(hud, sim)
    # Isolate the fixture from the real landmarks.
    layers.by_chunk = {k: [p for p in pts if p[3] in ("A", "B")] for k, pts in layers.by_chunk.items()}

    def icons():
        with patch.object(ml.rl, "draw_texture_pro") as draw:
            layers.minimap(hud, sim, lambda x, y: (100+x/2, 100+y/2),
                           (0, 0, 200, 200), "circle", (0, 0), .5)
            return [call.args[1] for call in draw.call_args_list]

    shop = next(p[0] for p in layers.static if p[3] == "B")
    assert icons() == [ml.ICONS["pistol"], ml.ICONS["shops"]]
    layers.hidden.update({"arms", "shops"})
    assert not icons()
    layers.hidden.remove("arms")
    assert icons() == [ml.ICONS["pistol"]]
    layers.hidden.clear()
    layers.open.clear()
    assert icons() == [ml.ICONS["arms"], ml.ICONS["shops"]]
    layers.open.add("shops")
    assert icons() == [ml.ICONS[layers.icon(shop)]] * 2
    layers.open.add("arms")
    layers.focus = "pistol"
    assert icons() == [ml.ICONS["pistol"]]
    sim.pickups[0][3] = False
    assert not icons()
    sim.pickups.append([40, 0, "pistol", True])
    assert icons() == [ml.ICONS["pistol"]]
    sim.pickups.pop()
    sim.pickups.append([500, 0, "pistol", True])
    assert not icons()
    sim.pickups = [[0, 0, "pistol", True]]
    assert icons() == [ml.ICONS["pistol"]]
    layers.focus = None
    to = lambda x, y: (x, y)
    pts = [("shop", 13, 13, ""), ("shop", 100, 100, ""), ("shop", 195, 100, "")]
    for shape in ("circle", "chamfer", "rounded_sq"):
        assert list(layers.clusters(pts, to, (0, 0, 200, 200), 20, shape)) == [(100, 100)]
    assert len(layers.clusters(pts, to, (0, 0, 200, 200), 20, "square")) == 2
    assert list(layers.clusters(pts, to, (0, 0, 200, 55), 12, "square")) == [(13, 13)]


if __name__ == "__main__":
    test_icons()
    test_layers()
    test_minimap()
    print("Map layers OK")
