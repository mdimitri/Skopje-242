"""Render the real Hud.draw (src/hud.py) over a stand-in backdrop with a fake sim, to PNGs. Run: xvfb-run -a python tools/hud_preview.py out_dir
No world data needed; the minimap uses a generated stand-in map. Scenes: foot, car, wanted, banner."""
import os, sys, math, types, random
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
import numpy as np
import pyray as rl
import font, hud as H, fx, actors, vehicles, maplayers

OUT = sys.argv[1] if len(sys.argv) > 1 else "."
os.makedirs(OUT, exist_ok=True)
SW, SH = 1600, 900
rl.set_trace_log_level(rl.LOG_ERROR)
rl.init_window(SW, SH, "hud")
font.load()

# stand-in overview map: pale streets + blocks
N = 1024
rng = np.random.default_rng(3)
img = np.full((N, N, 4), (226, 222, 210, 255), np.uint8)
for i in range(0, N, 64):
    img[i:i + 14, :, :3] = (250, 248, 240); img[:, i:i + 14, :3] = (250, 248, 240)
for _ in range(300):
    x, y = rng.integers(0, N - 40, 2); w, h = rng.integers(10, 40, 2)
    img[y:y + h, x:x + w, :3] = (206, 200, 190)
img[500:700, 100:400, :3] = (170, 205, 150)
_buf = rl.ffi.new('unsigned char[]', img.tobytes())
ov = rl.load_texture_from_image(rl.Image(_buf, N, N, 1, rl.PIXELFORMAT_UNCOMPRESSED_R8G8B8A8))
rl.set_texture_filter(ov, rl.TEXTURE_FILTER_BILINEAR)

class Any:                                   # permissive stand-in: any attribute is another Any, iterates empty
    def __getattr__(s, k): return Any()
    def __iter__(s): return iter(())
    def __call__(s, *a, **k): return Any()
W = types.SimpleNamespace(hx=5500.0, hy=3500.0, chunk=120, sg=50, drive_cells={}, edges=[], roads=[], stations=[])
hud = H.Hud(W, ov, N)
hud.layers = maplayers.Layers({"map_layers": "arms"})
hud.layers.texture = rl.load_texture(os.path.join(ROOT, "assets", "map_icons.png"))
hud._street_label = lambda *a: None

def mk(mode, wanted_level=0, state="pursuit"):
    car = types.SimpleNamespace(h=0.6, speed=23.0, health=62.0, name="Zastava 101 Skala", fuel=0.34, kind="car", ammo=0, x=0, y=0, alive=True)
    wk = types.SimpleNamespace(h=0.6, health=71.0, weapon="pistol", ammo=14, hurt_t=0.0, cause="", x=0, y=0)
    wd = types.SimpleNamespace(active=wanted_level > 0, level=wanted_level, state=state, flash=0.1, units=[], last_seen=(0, 0),
                               evade_fraction=lambda: 0.45)
    sim = types.SimpleNamespace(stats=dict(burek=7, peds=23, ko=4, stolen=2, boom=1, deaths=0), money=48250, money_pulse=0.0,
        clock=types.SimpleNamespace(label=lambda: "21:40", rush=False, dark=0.9), car=car, walker=wk, mode=mode,
        pickups=[[210, -270, "pistol", True]], bodies=[], transit=Any(), kit=None, kiosks=[],
        missions=types.SimpleNamespace(enabled=False, catalog={}), traffic=types.SimpleNamespace(cars=[]), services=types.SimpleNamespace(jobs=[]),
        w=W, trains=None, wanted=wd, compounds=None, near_kiosk=lambda x, y: None, focus=lambda: (300.0, -200.0, 0, 0))
    return sim

def backdrop():
    rl.draw_rectangle_gradient_v(0, 0, SW, SH, rl.Color(24, 30, 52, 255), rl.Color(70, 64, 60, 255))
    rl.draw_rectangle(0, int(SH * 0.62), SW, SH, rl.Color(52, 52, 56, 255))
    for i in range(9):
        rl.draw_rectangle(60 + i * 190, int(SH * 0.78), 100, 8, rl.Color(200, 200, 190, 255))
    for i in range(14):
        rl.draw_rectangle(30 + i * 118, int(SH * 0.25) + (i * 37) % 120, 70, int(SH * 0.37) - (i * 37) % 120, rl.Color(36 + i * 3, 38, 46, 255))

def shoot(name, mode, prompt=None, banner=None, place=False, wl=0, state="pursuit", extra=None):
    sim = mk(mode, wl, state); hud.place = ("", "", 0.0)
    hud.banner = (banner, 3.0) if banner else ("", 0.0)
    if place:
        hud.set_place("Карпош", "Квартот на високите куќи", 5); hud.place_t0 = 5.0; hud.place = ("Карпош", "Квартот на високите куќи", 4.0)
    rl.begin_drawing()
    rl.clear_background(rl.BLACK)
    backdrop(); rl.rl_disable_backface_culling()
    if extra: extra()
    hud.draw(sim, SW, SH, False, prompt, None, 1.0)
    rl.rl_draw_render_batch_active()
    im = rl.load_image_from_screen()
    rl.end_drawing()
    rl.export_image(im, os.path.join(OUT, name + ".png"))

def bubbles():
    pop = fx.Popups()
    class C:  # camera stand-in: patch world_to_screen
        pass
    import hud as _h
    rl.get_world_to_screen = lambda p, c: rl.Vector2(p.x, p.y)
    for t, x, y, col in (("Море, ајде бе!", 760, 430, (255, 255, 255)), ("Дај еден бурек, чичо", 980, 470, (255, 220, 120))):
        pop.items.append([t, x, y, 0, 3.0, 3.2, col, 22, None, 1.0])
    cam = types.SimpleNamespace(position=rl.Vector3(0, 0, -10), target=rl.Vector3(0, 0, 10))
    pop.draw(cam)
    _h.draw_labels([("Кафана Македонија", 0, 0, 0, "poi:cafe")], cam, 0, 0, SW, SH)

hud.layers.prepare(hud, mk("foot"))
shoot("foot", "foot", prompt="Влези во киоск  [F]")
shoot("car", "car", banner="Новата песна: Рокенрол")
shoot("wanted", "car", wl=3)
shoot("search", "foot", wl=2, state="search", place=True)
shoot("bubbles", "foot", extra=bubbles)
rl.unload_texture(hud.layers.texture)
print("done")
