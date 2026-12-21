"""GPU smoke test for every playable cockpit and its side-glass cutout."""
from pathlib import Path
import sys
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import numpy as np
import pyray as rl

import actors
import cockpit
import vehicles


def main():
    sample = np.zeros((32, 48, 4), dtype=np.uint8)
    sample[8:24, 16:32, 3] = 255
    sample[:, -2:] = 255
    assert cockpit.cockpit_art._sprite(sample).shape == (16, 16, 4)
    rl.set_trace_log_level(rl.LOG_WARNING)
    rl.set_config_flags(rl.FLAG_WINDOW_HIDDEN)
    rl.init_window(800, 450, "Cockpit artwork test")
    cab = cockpit.Cockpit(str(ROOT))
    clock = SimpleNamespace(dark=0.1)
    weather = SimpleNamespace(rain=0.72)
    world = SimpleNamespace(ground_y=lambda x, y: 0.0)
    try:
        for kind in sorted(cockpit.INTERIORS):
            car = actors.Body(0, 0, 0, kind)
            car.wheel, car.braking, car.honk_t = 0.15, True, 1.0
            expected = None if kind in vehicles.BIKES else car
            assert cockpit.available_car(SimpleNamespace(car=car, mode="car")) is expected, kind
            cab.select(car)
            cam = cab.camera(world, 1, 1 / 60)
            assert cam.target.y < cam.position.y, f"Camera must look slightly down at road for vehicle {kind}"
            if cab.dash is None:
                cab._load()
            else:
                cab._ensure_art()
            assert cab.dash.id and cab.window_mask.id
            assert cab.gps(800, 450).width > 30
            if kind in cockpit.cockpit_art.SHEETS:
                assert len(cab.parts) == 6 and all(t.id and t.width > 5 and t.height > 5 for t in cab.parts.values())
                assert cab.glass_masks["left"].id and cab.glass_masks["rear"].id
                lbox = cab.glass_boxes["left"]
                assert (lbox[0] + lbox[2]) * 0.5 <= 0.52, f"Side mirror {kind} not canonically left-oriented: {lbox}"
                gbox = cab.glass_boxes["gps"]
                assert (gbox[2] - gbox[0]) > 0.30 and (gbox[3] - gbox[1]) > 0.30, f"GPS box too small for {kind}: {gbox}"
            mask = rl.load_image_from_texture(cab.window_mask)
            try:
                pixels = np.frombuffer(rl.ffi.buffer(mask.data, 320 * 180 * 4), dtype=np.uint8).reshape(180, 320, 4)
                assert not pixels[:, 70:250, :2].any(), kind
                assert pixels[:, :70, 0].any() and pixels[:, 250:, 1].any(), kind
            finally:
                rl.unload_image(mask)
            cab._ensure_dials_cache(450 * 1.055 * 0.56)
            for side in (-1, 1):
                car.indicator = side
                cab.look(side, 1.0)
                cab.side_sign, cab.left_at = side, 1.0
                rl.begin_drawing()
                try:
                    rl.clear_background(rl.SKYBLUE)
                    cab.draw(800, 450, clock, weather, 1.3, 1 / 60, None, False, True, 0.2)
                finally:
                    rl.end_drawing()
        print(f"{len(cockpit.INTERIORS)} cockpits passed the GPU draw and side-window mask checks")
    finally:
        cab.close()
        rl.close_window()


if __name__ == "__main__":
    main()
