"""Render a source GLB with no dependency on game drawing modules."""
import argparse
import math
import sys
from cook import cook, ROOT, TIERS
import pyray as rl
from renderer_v2.device import Device


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--site", default="osm_1001530936*")
    parser.add_argument("--tier", choices=TIERS, default="ultra")
    parser.add_argument("--capture", action="store_true")
    args = parser.parse_args()
    path, = (ROOT / "assets/buildings").glob(args.site + "/*.glb")
    _, page = next(cook(path, [args.tier]))
    center = (page.position.max(0) + page.position.min(0)) * .5
    scale = float(max(page.position.max(0) - page.position.min(0)))
    if args.capture:
        rl.set_config_flags(rl.FLAG_WINDOW_HIDDEN)
    rl.init_window(1280, 720, "Skopje 242 | V2 | arrows orbit, N night, R rain, D inspect")
    device = Device()
    try:
        device.upload(page)
        out = ROOT / "output/v2"
        out.mkdir(parents=True, exist_ok=True)
        angle, elevation, day, wet, debug = .4, .02, 1, 0, 0
        frame = 0
        rl.set_target_fps(60)
        while not rl.window_should_close():
            if args.capture:
                day, wet = int(frame != 1), int(frame == 1)
                elevation = .75 if frame == 2 else .02
                debug = max(0, frame - 2)
            else:
                dt = rl.get_frame_time()
                angle += dt*(rl.is_key_down(rl.KEY_RIGHT)-rl.is_key_down(rl.KEY_LEFT))
                elevation = max(-.3, min(1.45, elevation + dt*(rl.is_key_down(rl.KEY_UP)-rl.is_key_down(rl.KEY_DOWN))))
                day ^= rl.is_key_pressed(rl.KEY_N)
                wet ^= rl.is_key_pressed(rl.KEY_R)
                debug = (debug + rl.is_key_pressed(rl.KEY_D)) % 5
            r = scale*1.25
            x, y, z = map(float, center)
            eye = rl.Vector3(x+r*math.cos(elevation)*math.sin(angle), y+r*math.sin(elevation),
                             z+r*math.cos(elevation)*math.cos(angle))
            cam = rl.Camera3D(eye, rl.Vector3(x,y,z), rl.Vector3(0,1,0), 40, rl.CAMERA_PERSPECTIVE)
            rl.begin_drawing()
            rl.clear_background(rl.Color(166,198,229,255) if day else rl.Color(15,23,48,255))
            device.draw(cam, (.45, .68, .68, day), (wet, 1, debug, 0))
            if args.capture:
                image = rl.load_image_from_screen()
                try:
                    if not rl.export_image(image, str(out / f"{args.tier}-{frame}.png")):
                        raise RuntimeError("capture failed")
                finally:
                    rl.unload_image(image)
            rl.end_drawing()
            frame += 1
            if args.capture and frame == 7:
                break
        assert not set(sys.modules).intersection({"gl3d","render","bake","night","present","lightmap","farview","buildinglod","sunshadow"})
    finally:
        device.close()
        rl.close_window()


if __name__ == "__main__":
    main()
