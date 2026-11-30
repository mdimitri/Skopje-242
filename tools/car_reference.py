"""Reference sheets for the low-poly car meshes: one JPEG per car with the reference photo, the game's render and its wireframe.

    xvfb-run -a python3 tools/car_reference.py PHOTO_DIR [out_dir]     (default out_dir: assets/cars/reference)

PHOTO_DIR holds <slug>.jpg or <slug>__<n>.jpg per car (slugs from assets/cars/cars.json).  The render is the game's own model, paint index PAINT[slug]
or the first palette colour; the wireframe is the same model's triangles.
"""
import glob
import json
import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))
import pyray as rl  # noqa: E402
from PIL import Image  # noqa: E402

import carmesh  # noqa: E402
import gl3d  # noqa: E402
import vehicles  # noqa: E402

PAINT = {"fiat_stilo": 5, "opel_corsa_c": 4, "zastava_101_skala": 0, "smart_fortwo": 4, "vw_golf_mk2": 4, "mercedes_w201": 3, "zastava_yugo": 0,
         "lada_niva": 6, "trabant_601": 2}
CW, CH = 520, 320
V3 = rl.Vector3


def shot(model, wire, yaw, length):
    a = math.radians(yaw)
    cam = rl.Camera3D(V3(math.sin(a) * 30, 30 * 0.45, math.cos(a) * 30), V3(0, 0.75, 0), V3(0, 1, 0), max(length * 0.62, 3.0) / 1.05,
                      rl.CAMERA_ORTHOGRAPHIC)
    for _ in range(2):
        rl.begin_drawing()
        rl.clear_background(rl.Color(244, 244, 246, 255) if wire else rl.Color(214, 216, 220, 255))
        rl.begin_mode_3d(cam)
        if wire:
            rl.draw_model_ex(model, V3(0, 0, 0), V3(0, 1, 0), 0.0, V3(1, 1, 1), rl.Color(250, 250, 252, 255))
            rl.draw_model_wires_ex(model, V3(0, 0, 0), V3(0, 1, 0), 0.0, V3(1, 1, 1), rl.Color(40, 44, 56, 255))
        else:
            rl.draw_model_ex(model, V3(0, 0, 0), V3(0, 1, 0), 0.0, V3(1, 1, 1), rl.WHITE)
        rl.end_mode_3d()
        rl.end_drawing()
    path = "/tmp/_car_ref.png"
    rl.export_image(rl.load_image_from_screen(), path)
    return Image.open(path).convert("RGB").resize((CW, CH))


def contain(img):
    img = img.convert("RGB")
    s = min(CW / img.width, CH / img.height)
    img = img.resize((max(1, int(img.width * s)), max(1, int(img.height * s))))
    out = Image.new("RGB", (CW, CH), (255, 255, 255))
    out.paste(img, ((CW - img.width) // 2, (CH - img.height) // 2))
    return out


def main():
    photos = sys.argv[1]
    outdir = sys.argv[2] if len(sys.argv) > 2 else os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "cars", "reference")
    os.makedirs(outdir, exist_ok=True)
    rl.set_trace_log_level(rl.LOG_ERROR)
    rl.init_window(CW, CH, "ref")
    rl.set_target_fps(60)
    rl.rl_disable_backface_culling()
    for name, slug in sorted(carmesh._index().items(), key=lambda kv: kv[1]):
        k = vehicles.IDS.index(name)
        found = sorted(glob.glob(os.path.join(photos, slug + ".jpg")) + glob.glob(os.path.join(photos, slug + "__*.jpg")))
        sheet = Image.new("RGB", (CW * 3, CH), (255, 255, 255))
        sheet.paste(contain(Image.open(found[-1] if len(found) == 1 else found[0])) if found else Image.new("RGB", (CW, CH), (255, 255, 255)), (0, 0))
        m = gl3d.car_model(k, PAINT.get(slug, 0) if vehicles.FIXED[k] is None else 0)
        L = vehicles.DIMS[k][0]
        sheet.paste(shot(m, False, 35, L), (CW, 0))
        sheet.paste(shot(m, True, 35, L), (CW * 2, 0))
        sheet.save(os.path.join(outdir, slug + ".jpg"), quality=88)
        print(slug, "photo" if found else "NO PHOTO")
    rl.close_window()


if __name__ == "__main__":
    main()
