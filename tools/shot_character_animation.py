"""Render the real character meshes as animation GIFs and contact sheets.

Usage: python tools/shot_character_animation.py <output directory>
"""
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
import pyray as rl
from PIL import Image, ImageDraw
import characterart
import gl3d
import weaponart

out = Path(sys.argv[1])
out.mkdir(parents=True, exist_ok=True)
W, H = 300, 300
V = rl.Vector3
rl.set_trace_log_level(rl.LOG_WARNING)
rl.set_config_flags(rl.FLAG_WINDOW_HIDDEN)
rl.init_window(W, H, 'Character animation review')
rl.rl_disable_backface_culling()
texture = gl3d.ped_atlas(3)
umb_model = gl3d.umbrella_models()[3]
views = {'side': (0, 1.3, 5), 'front': (5, 1.3, 0)}
sequences = {
    'walk': (list(range(characterart.WALK_BASE, characterart.WALK_BASE + characterart.GAIT_STEPS)), 70, None),
    'walk_umbrella': (list(range(characterart.UMB_WALK_BASE, characterart.UMB_WALK_BASE + characterart.GAIT_STEPS)), 70, 'umbrella'),
    'run': (list(range(characterart.RUN_BASE, characterart.RUN_BASE + characterart.GAIT_STEPS)), 50, None),
    'run_umbrella': (list(range(characterart.UMB_RUN_BASE, characterart.UMB_RUN_BASE + characterart.GAIT_STEPS)), 50, 'umbrella'),
    'landing': ([16] + list(range(48, 56)) + [12, 12], 125, None),
}
with tempfile.TemporaryDirectory() as tmp:
    shot = str(Path(tmp) / 'frame.png')
    for arch, name in ((100, 'hero'), (0, 'pedestrian')):
        for action, (frames, duration, prop) in sequences.items():
            for view, eye in views.items():
                images = []
                camera = rl.Camera3D(V(*eye), V(0, 1.0, 0), V(0, 1, 0), 3.2, rl.CAMERA_ORTHOGRAPHIC)
                for frame in frames:
                    arrays, grip = gl3d.ped_visual(arch, 0, frame, 0, 3)
                    model = gl3d.make_model(*arrays)
                    gl3d.set_texture(model, texture)
                    for _ in range(2):
                        rl.begin_drawing()
                        rl.clear_background(rl.Color(205, 210, 215, 255))
                        rl.begin_mode_3d(camera)
                        rl.draw_grid(10, .5)
                        rl.draw_model(model, V(0, 0, 0), 1, rl.WHITE)
                        if prop == 'umbrella' and grip is not None and len(grip) > 2:
                            lh = grip[2]
                            rl.draw_model(umb_model, V(lh[0], lh[1], lh[2]), 1, rl.WHITE)
                        rl.end_mode_3d()
                        rl.end_drawing()
                    image = rl.load_image_from_screen()
                    rl.export_image(image, shot)
                    rl.unload_image(image)
                    images.append(Image.open(shot).convert('RGB'))
                    gl3d.free_model(model)
                stem = f'{name}_{action}_{view}'
                images[0].save(out / f'{stem}.gif', save_all=True, append_images=images[1:],
                               duration=duration, loop=0)
                sheet = Image.new('RGB', (W * 4, (H + 22) * ((len(images) + 3) // 4)), 'white')
                draw = ImageDraw.Draw(sheet)
                for i, image in enumerate(images):
                    x, y = (i % 4) * W, (i // 4) * (H + 22)
                    sheet.paste(image, (x, y + 22))
                    draw.text((x + 8, y + 4), f'{stem}  frame {frames[i]}', fill='black')
                sheet.save(out / f'{stem}.png')
    weapon_sequences = {
        'pistol': ([characterart.GUN1_IDLE, *range(characterart.GUN1_FIRE_BASE, characterart.GUN1_FIRE_BASE + 4),
                    *range(characterart.GUN1_WALK_BASE, characterart.GUN1_WALK_BASE + 3)], 'pistol', 120),
        'kalash': ([characterart.GUN2_IDLE, *range(characterart.GUN2_FIRE_BASE, characterart.GUN2_FIRE_BASE + 4),
                    *range(characterart.GUN2_WALK_BASE, characterart.GUN2_WALK_BASE + 3)], 'kalash', 120),
        'zolja': ([characterart.RPG_IDLE, *range(characterart.RPG_FIRE_BASE, characterart.RPG_FIRE_BASE + 4),
                   *range(characterart.RPG_WALK_BASE, characterart.RPG_WALK_BASE + 3)], 'zolja', 120),
        'machete': (list(range(characterart.SLASH_BASE, characterart.SLASH_BASE + 8)), 'machete', 75),
        'bat': (list(range(60, 68)), 'bat', 75),
    }
    for action, (frames, wkind, duration) in weapon_sequences.items():
        wm = gl3d.weapon_model(wkind)
        for view, eye in views.items():
            images = []
            camera = rl.Camera3D(V(*eye), V(0, 1.0, 0), V(0, 1, 0), 3.0, rl.CAMERA_ORTHOGRAPHIC)
            for frame in frames:
                arrays, grip = gl3d.ped_visual(100, 0, frame, 0, 3)
                model = gl3d.make_model(*arrays)
                gl3d.set_texture(model, texture)
                hand, fa = grip[0], grip[1]
                if wkind == 'bat' and 60 <= frame <= 67:
                    u = (frame - 60 + 0.5) / 8.0
                    pitch, yaw = 0.1 + 0.9 * (1.0 - u) ** 2, -weaponart.swing_az(u)
                elif characterart.SLASH_BASE <= frame < characterart.SLASH_BASE + 8:
                    u = (frame - characterart.SLASH_BASE + 0.5) / 8.0
                    e = u * u * (3.0 - 2.0 * u)
                    pitch, yaw = 1.2 - 1.9 * e, -0.8 + 1.9 * e
                elif characterart.GUN1_IDLE <= frame < characterart.GUN1_FIRE_BASE + 4:
                    pitch = (0.28, 0.16, 0.06, 0.0)[frame - characterart.GUN1_FIRE_BASE] if frame >= characterart.GUN1_FIRE_BASE else 0.0
                    yaw = 0.0
                elif characterart.GUN2_IDLE <= frame < characterart.GUN2_FIRE_BASE + 4:
                    pitch = (0.22, 0.13, 0.05, 0.0)[frame - characterart.GUN2_FIRE_BASE] if frame >= characterart.GUN2_FIRE_BASE else 0.0
                    yaw = 0.0
                elif characterart.RPG_IDLE <= frame < characterart.RPG_FIRE_BASE + 4:
                    pitch = (0.16, 0.09, 0.03, 0.0)[frame - characterart.RPG_FIRE_BASE] if frame >= characterart.RPG_FIRE_BASE else 0.0
                    yaw = 0.0
                else:
                    pitch, yaw = 0.0, 0.0
                Mh = rl.matrix_multiply(rl.matrix_multiply(rl.matrix_scale(1.1, 1.1, 1.1), rl.matrix_rotate_z(pitch)),
                                        rl.matrix_multiply(rl.matrix_rotate_y(yaw), rl.matrix_translate(*hand)))
                wm.transform = Mh
                for _ in range(2):
                    rl.begin_drawing()
                    rl.clear_background(rl.Color(205, 210, 215, 255))
                    rl.begin_mode_3d(camera)
                    rl.draw_grid(10, .5)
                    rl.draw_model(model, V(0, 0, 0), 1, rl.WHITE)
                    rl.draw_model(wm, V(0, 0, 0), 1, rl.WHITE)
                    rl.end_mode_3d()
                    rl.end_drawing()
                image = rl.load_image_from_screen()
                rl.export_image(image, shot)
                rl.unload_image(image)
                images.append(Image.open(shot).convert('RGB'))
                gl3d.free_model(model)
            stem = f'hero_{action}_{view}'
            images[0].save(out / f'{stem}.gif', save_all=True, append_images=images[1:], duration=duration, loop=0)
            sheet = Image.new('RGB', (W * 4, (H + 22) * ((len(images) + 3) // 4)), 'white')
            draw = ImageDraw.Draw(sheet)
            for i, image in enumerate(images):
                x, y = (i % 4) * W, (i // 4) * (H + 22)
                sheet.paste(image, (x, y + 22))
                draw.text((x + 8, y + 4), f'{stem}  frame {frames[i]}', fill='black')
            sheet.save(out / f'{stem}.png')
        gl3d.free_model(wm)
rl.unload_texture(texture)
rl.close_window()
