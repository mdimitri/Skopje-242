"""Compare the native minimap against Python after drawing to the same render texture."""
from importlib.util import module_from_spec
from pathlib import Path
import math
import sys
from types import SimpleNamespace as Record
from unittest.mock import patch

import pyray as rl
import raylib as RL
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import hud


def body(i):
    return Record(x=math.cos(i*1.1) * (i%220), y=math.sin(i*1.1) * (i%220), alive=i%7 != 0)


def scene():
    return Record(bodies=[body(i) for i in range(600)],
                  transit=Record(buses=[Record(body=body(i)) for i in range(12)] + [Record(body=None)]),
                  traffic=Record(cars=[body(i) for i in range(650, 860)]))


def render(mod, sim, circle, texture, target):
    rl.begin_texture_mode(target)
    rl.clear_background(rl.BLACK)
    if circle:
        RL.rlSetTexture(texture.id)
        RL.rlBegin(RL.RL_TRIANGLES)
        RL.rlColor4ub(255, 255, 255, 255)
        mod._mm_disc(hud._MM_RING, 150., 145., 125., .47, .55, .4, .36)
        RL.rlEnd()
    RL.rlSetTexture(0)
    RL.rlBegin(RL.RL_QUADS)
    mod._mm_traffic(sim, sim.bodies[123], 12., -40., 192., 142.5, 170., .625, 25, 20, 250, 250 if circle else 173, circle)
    RL.rlEnd()
    rl.end_texture_mode()


def pixels(target):
    img = rl.load_image_from_texture(target.texture)
    try:
        return bytes(rl.ffi.buffer(img.data, img.width*img.height*4))
    finally:
        rl.unload_image(img)


def reference():
    mod = module_from_spec(hud.__spec__)
    with patch("frame_native.bind_graphics", return_value=None):
        hud.__spec__.loader.exec_module(mod)
    return mod


if __name__ == "__main__":
    if hud._mm_traffic.__module__ != "_frame":
        print("SKIP native minimap unavailable")
        sys.exit()
    ref, sim = reference(), scene()
    rl.set_config_flags(rl.FLAG_WINDOW_HIDDEN)
    rl.init_window(300, 300, "Minimap")
    img = rl.gen_image_checked(64, 64, 8, 8, rl.GREEN, rl.BLUE)
    texture = rl.load_texture_from_image(img)
    rl.unload_image(img)
    target = rl.load_render_texture(300, 300)
    try:
        for circle in (True, False):
            render(ref, sim, circle, texture, target)
            expected = pixels(target)
            assert bytes((250, 190, 40, 255)) in expected
            render(hud, sim, circle, texture, target)
            assert pixels(target) == expected
        print("PASS native circular and rectangular vehicle maps match Python exactly")
    finally:
        rl.unload_render_texture(target)
        rl.unload_texture(texture)
        rl.close_window()
