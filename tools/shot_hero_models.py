"""Contact sheets of the heroes and street roles (their skinned models), in the game's poses with the game's weapons, umbrella and two-wheelers.

Usage: xvfb-run -a python3 tools/shot_hero_models.py <output directory> [name ...] [--sheet name] [--tier 1|2|3]
"""
import argparse
import math
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
import pyray as rl
from PIL import Image, ImageDraw
import characterart as C
import gl3d
import heromesh
import render
import vehicles

ap = argparse.ArgumentParser()
ap.add_argument('out'); ap.add_argument('heroes', nargs='*'); ap.add_argument('--sheet'); ap.add_argument('--tier', type=int, default=3)
a = ap.parse_args()
out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
W, H = 260, 340
bikes = {vehicles.EXTRA[k]: k for k in vehicles.BIKES}
# name: (frame, weapon, umbrella, vehicle kind, camera yaw)
SHEETS = {
    'free': [(12, None), *[(C.WALK_BASE + k, None) for k in (0, 4, 8, 12)], *[(C.RUN_BASE + k, None) for k in (0, 3, 8, 11)], (16, None), (17, None), (3, None)],
    'body': [(2, None), *[(k, None) for k in (40, 42, 44, 46)], *[(k, None) for k in (48, 50, 52, 54)], (88, None), (80, None), (84, None)],
    'guns': [(C.GUN1_IDLE, 'pistol'), (C.GUN1_FIRE_BASE, 'revolver'), (C.GUN1_WALK_BASE + 2, 'uzi'), (C.GUN1_RUN_BASE + 2, 'smg'), (C.GUN2_IDLE, 'kalash'), (C.GUN2_FIRE_BASE, 'shotgun'),
             (C.GUN2_WALK_BASE + 2, 'kalash'), (C.GUN2_RUN_BASE + 2, 'shotgun'), (C.RPG_IDLE, 'zolja'), (C.RPG_FIRE_BASE, 'zolja'), (C.RPG_WALK_BASE + 2, 'zolja'), (C.RPG_RUN_BASE + 2, 'zolja')],
    'melee': [(12, 'bat'), *[(k, 'bat') for k in (60, 62, 64, 66, 67)], (12, 'machete'), *[(C.SLASH_BASE + k, 'machete') for k in (0, 3, 6)], (C.SNIP_BASE, 'cutters'), (C.SNIP_BASE + 2, 'cutters')],
    'fists': [*[(C.PUNCH_BASE + k, 'knuckles') for k in range(4)], *[(C.KICK_BASE + k, None) for k in range(4)], (C.WALK_BASE + 4, 'chain'), (C.RUN_BASE + 4, 'machete'), (4, None), (5, None)],
    'umbrella': [(C.UMB_IDLE, 'umbrella'), *[(C.UMB_WALK_BASE + k, 'umbrella') for k in (0, 4, 8, 12)], *[(C.UMB_RUN_BASE + k, 'umbrella') for k in (0, 4, 8, 12)], (C.UMB_JUMP, 'umbrella')],
    'street': [(12, None), (0, None), (C.WALK_BASE + 4, None), (C.RUN_BASE + 4, None), (13, None), (3, None), (4, None), (C.CPR_BASE, None), (88, None), (2, None), (C.UMB_WALK_BASE + 4, 'umbrella')],
    'ride': [(13 if name != 'kick' else 12, k) for name, k in bikes.items()],
}
rl.set_trace_log_level(rl.LOG_WARNING)
rl.set_config_flags(rl.FLAG_WINDOW_HIDDEN)
rl.init_window(W, H, 'heroes')
texture = gl3d.ped_atlas(3)


class Stage:                                        # what Renderer._held needs
    picks = {}

    def pick_model(self, kind):
        if kind not in self.picks:
            self.picks[kind] = gl3d.pickup_model(kind)
        return self.picks[kind]

    def _moving_part(self, model, matrix, tint, key):
        rl.draw_model(model, rl.Vector3(0, 0, 0), 1, tint)


target = rl.load_render_texture(W, H)
for hero in a.heroes or heromesh.HAND:
    arch = C._HERO_IDS[hero] if hero in C._HERO_IDS else vehicles.PED_IDS.index(hero)
    for name, shots in SHEETS.items():
        if (a.sheet and a.sheet != name) or (name == 'street') != (arch < 100):
            continue
        sheet = Image.new('RGB', (W * len(shots), H * 2))
        for col, (frame, thing) in enumerate(shots):
            ride = name == 'ride'
            arrays, grip = gl3d.ped_visual(arch, (2 * (frame == 12) if ride else int(thing is not None and arch >= 100)), frame, 0, a.tier)
            person = gl3d.make_model(*arrays)
            if a.tier > 1:
                gl3d.set_texture(person, texture)
            for row, yaw in enumerate((35, 90)):    # three quarters, then the hero's right side
                e = math.radians(yaw)
                camera = rl.Camera3D(rl.Vector3(6 * math.cos(e), 1.9, 6 * math.sin(e)), rl.Vector3(.1, 1.05, 0), rl.Vector3(0, 1, 0), 2.7, rl.CAMERA_ORTHOGRAPHIC)
                rl.begin_texture_mode(target)
                rl.clear_background(rl.Color(205, 210, 215, 255))
                rl.begin_mode_3d(camera)
                rl.draw_grid(10, .5)
                if ride:
                    seat = frame == 13
                    rl.draw_model(person, rl.Vector3(-.3 if seat else 0, 0 if seat else .2, 0), 1, rl.WHITE)
                    if (thing, 0) not in Stage.picks:
                        Stage.picks[thing, 0] = gl3d.car_model(thing, 0)
                    rl.draw_model(Stage.picks[thing, 0], rl.Vector3(0, 0, 0), 1, rl.WHITE)
                else:
                    rl.draw_model(person, rl.Vector3(0, 0, 0), 1, rl.WHITE)
                    if thing == 'umbrella':
                        rl.draw_model(gl3d.umbrella_models()[3], rl.Vector3(*grip[2]), 1, rl.WHITE)
                    elif thing:
                        render.Renderer._held(Stage(), thing, 0, 0, 0, 0, frame, grip)
                rl.end_mode_3d()
                rl.end_texture_mode()
                image = rl.load_image_from_texture(target.texture)
                sheet.paste(Image.frombytes('RGBA', (W, H), bytes(rl.ffi.buffer(image.data, W * H * 4))).transpose(Image.FLIP_TOP_BOTTOM).convert('RGB'), (col * W, row * H))
                rl.unload_image(image)
            gl3d.free_model(person)
            ImageDraw.Draw(sheet).text((col * W + 5, 5), f'{hero} {frame} {thing if thing is not None else ""}', fill=(20, 24, 28))
        sheet.save(out / f'{hero}_{name}.png')
