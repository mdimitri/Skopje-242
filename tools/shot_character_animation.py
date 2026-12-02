"""Render the real character meshes as animation GIFs and contact sheets.

Usage: python tools/shot_character_animation.py <output directory>
"""
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
import pyray as rl
from PIL import Image, ImageDraw
import gl3d

out = Path(sys.argv[1])
out.mkdir(parents=True, exist_ok=True)
W, H = 300, 300
V = rl.Vector3
rl.set_trace_log_level(rl.LOG_WARNING)
rl.set_config_flags(rl.FLAG_WINDOW_HIDDEN)
rl.init_window(W, H, 'Character animation review')
rl.rl_disable_backface_culling()
texture = gl3d.ped_atlas(3)
views = {'side': (0, 1.3, 5), 'front': (5, 1.3, 0)}
sequences = {'run': (list(range(30, 38)), 110),
             'landing': ([16] + list(range(48, 56)) + [12, 12], 125)}
with tempfile.TemporaryDirectory() as tmp:
    shot = str(Path(tmp) / 'frame.png')
    for arch, name in ((100, 'hero'), (0, 'pedestrian')):
        for action, (frames, duration) in sequences.items():
            for view, eye in views.items():
                images = []
                camera = rl.Camera3D(V(*eye), V(0, .85, 0), V(0, 1, 0), 2.8, rl.CAMERA_ORTHOGRAPHIC)
                for frame in frames:
                    arrays, _ = gl3d.ped_visual(arch, 0, frame, 0, 3)
                    model = gl3d.make_model(*arrays)
                    gl3d.set_texture(model, texture)
                    for _ in range(2):
                        rl.begin_drawing()
                        rl.clear_background(rl.Color(205, 210, 215, 255))
                        rl.begin_mode_3d(camera)
                        rl.draw_grid(10, .5)
                        rl.draw_model(model, V(0, 0, 0), 1, rl.WHITE)
                        rl.end_mode_3d()
                        rl.end_drawing()
                    image = rl.load_image_from_screen()
                    rl.export_image(image, shot)
                    rl.unload_image(image)
                    images.append(Image.open(shot).convert('RGB'))
                    gl3d.free_model(model)
                stem = f'{name}_{action}_{view}'
                images[0].save(out / f'{stem}.gif', save_all=True, append_images=images[1:],
                               duration=50 if name == 'hero' and action == 'run' else duration, loop=0)
                sheet = Image.new('RGB', (W * 4, (H + 22) * ((len(images) + 3) // 4)), 'white')
                draw = ImageDraw.Draw(sheet)
                for i, image in enumerate(images):
                    x, y = (i % 4) * W, (i // 4) * (H + 22)
                    sheet.paste(image, (x, y + 22))
                    draw.text((x + 8, y + 4), f'{stem}  frame {frames[i]}', fill='black')
                sheet.save(out / f'{stem}.png')
rl.unload_texture(texture)
rl.close_window()
