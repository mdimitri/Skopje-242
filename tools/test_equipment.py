"""Run with the game Python. Add --render for the hidden GL preview pass."""
import math
from pathlib import Path
import re
import sys
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np
import pyray as rl

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT)]
import equipment as gear
import font


def player():
    missions = SimpleNamespace(enabled=True, active={"id": "06", "index": 0},
                               carried_item=lambda: None, prompt=lambda _: "[F]  Земи",
                               step=lambda: {"kind": "get"})
    return SimpleNamespace(walker=gear.actors.Walker(0, 0, 0), missions=missions,
                           mission_gps=SimpleNamespace(can_use=lambda _: False))


def test_wheel():
    sim = player()
    wk = sim.walker
    wk.give("bat")
    wk.sw_hit = set()
    wheel = gear.Wheel(sim)
    assert wheel.art("quest") == "album"
    assert wheel.key(wheel.group) == "bat"
    assert "pistol" not in wheel.available and "gps" not in wheel.available
    gear.equip(sim, "pistol")
    assert wk.weapon == "bat"
    gear.equip(sim, "umbrella")
    assert wk.weapon == sim.weapon == "fist" and wk.umbrella and wk.sw_hit is None
    gear.equip(sim, "bat")
    assert not wk.umbrella and wk.weapon == "bat"
    assert gear.sector(0, 0, 100) is None
    for i in range(len(gear.GROUPS)):
        assert gear.sector(75*math.sin(gear.STEP*i), -75*math.cos(gear.STEP*i), 100) == i
    keys = set()
    with patch.multiple(rl, is_key_pressed=keys.__contains__, is_window_focused=lambda: True,
                        get_mouse_position=lambda: rl.Vector2(500,350), is_mouse_button_pressed=lambda _: False,
                        get_mouse_wheel_move=lambda: 0):
        keys.add(rl.KEY_DOWN)
        assert wheel.update(1000,700) is None and wheel.key(wheel.group) == "chain"
        keys.clear()
        keys.add(gear.KEY)
        assert wheel.update(1000,700) is None
        keys.add(rl.KEY_ESCAPE)
        assert wheel.update(1000,700) == "cancel"
        keys.clear()
        keys.add(rl.KEY_Q)
        assert wheel.update(1000,700) is None and wheel.guide
        assert wheel.update(1000,700) is None and not wheel.guide
    assert wk.weapon == "bat"


def test_catalogue():
    keys = [k for _, group in gear.GROUPS for k in group]
    assert set(keys) == set(gear.LINES) and len(keys) == len(set(keys))
    assert len(gear.GROUPS) == len(gear.KITS) == len(gear.GUIDE_ART) == len(gear.CATEGORY_LINES)
    assert set(gear.items.TASK_ITEM.values()) <= gear.NAMES.keys()
    numbers = set()
    for _, _, pages in gear.KITS:
        for reference, _, _ in pages:
            ids = [int(n) for n in re.findall(r"\d+", reference)]
            numbers.update(range(ids[0], ids[-1]+1) if "–" in reference else ids)
    assert numbers == set(range(1,109))
    for k in gear.actors.WEAPONS:
        assert k in keys
        vertices, rgba = gear.weaponart.mesh(k)
        assert rgba.shape == (len(vertices), 4)
        a,b,c = vertices.reshape(-1,3,3).transpose(1,0,2)
        assert np.all(np.linalg.norm(np.cross(b-a,c-a),axis=1) > 0)


def render():
    rl.set_config_flags(rl.FLAG_WINDOW_HIDDEN)
    rl.init_window(1000,700,"Equipment")
    font.load()
    sim = player()
    sim.walker.guns = dict.fromkeys(gear.actors.WEAPONS, 18)
    wheel = gear.Wheel(sim)
    icons = {}
    for key in set(gear.items.TASK_ITEM.values()) | set(gear.ICONS) | set(gear.actors.WEAPONS):
        icons[key] = gear.preview(key)
    for wheel.guide in (False, True):
        for i, (_, keys) in enumerate(gear.GROUPS):
            wheel.group = i
            for j in range(len(gear.KITS[i][2] if wheel.guide else keys)):
                (wheel.pages if wheel.guide else wheel.slots)[i] = j
                wheel.prepare(icons)
                rl.begin_drawing()
                rl.clear_background(rl.GRAY)
                wheel.draw(sim,1000,700,icons)
                rl.end_drawing()
    for rt in icons.values():
        rl.unload_render_texture(rt)
    rl.close_window()


if __name__ == "__main__":
    test_wheel()
    test_catalogue()
    if "--render" in sys.argv:
        render()
    print("Equipment wheel OK")
