"""Offline promo capture: runs the real game in a hidden window, drives it from a reel script and saves every frame.

  python tools/promo/capture.py REEL_ID [--out DIR] [--scale 2] [--preview]

The game's files are not changed: everything is wrapped from outside, like tools/perf.py (the picture reaches further
than in play, see below).  The window is never shown or
focused, no sound is played, settings.json / saves / selfies are not written.  Frames go to DIR/f_NNNNN.jpg (30 fps,
1080x1920), the game's own sound to DIR/game.wav and the cut list to DIR/meta.json; post.py turns them into the .mp4.
--preview captures every 15th frame only (to check framing quickly)."""
import argparse
import hashlib
import inspect
import json
import math
import os
import random
import subprocess
import sys
import tempfile
import textwrap
import time
import traceback
import wave

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, "src"))
sys.path.insert(0, HERE)


def git_info(*args):
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace").stdout.strip()


capture_revision = git_info("rev-parse", "HEAD")
capture_changes = git_info("status", "--short", "--untracked-files=no")
ap = argparse.ArgumentParser()
ap.add_argument("reel")
ap.add_argument("--out", default="")
ap.add_argument("--scale", type=float, default=2.0, help="render this many times larger, then scale down (anti-aliasing)")
ap.add_argument("--preview", action="store_true")
ap.add_argument("--world", default="")
A = ap.parse_args()
OUT_W, OUT_H, FPS = 1080, 1920, 30                  # 2 simulation steps of 1/60 s per frame, unless timed()
W, H = int(OUT_W * A.scale), int(OUT_H * A.scale)
OUT = os.path.abspath(A.out or os.path.join(tempfile.gettempdir(), "sk242_promo", A.reel))
os.makedirs(OUT, exist_ok=True)
for f_ in os.listdir(OUT):
    if f_.startswith("f_") or f_ in ("game.wav", "meta.json"):
        os.remove(os.path.join(OUT, f_))

os.environ.update(SK242_PERF_KEEP_MODE="1", SK242_VSYNC="0", SK242_TRAFFIC_PROC="0")
if A.reel == "v03":
    os.environ["SK242_TEST_COCKPIT"] = "0"  # use the game's real Yugo interior and camera
sys.argv = ["main.py", "--test", "100000000", "--size", f"{W}x{H}", "--car", "--mute", "--log-suffix", "promo"]
if A.world:
    sys.argv += ["--world", A.world]
os.chdir(ROOT)

import gpu_choice  # noqa: E402
gpu_choice.prepare()                       # may relaunch: before anything is patched

import numpy as np  # noqa: E402
import pyray as rl  # noqa: E402
import fastrl  # noqa: F401,E402  (swaps pyray functions on import: patch after it)
from PIL import Image  # noqa: E402

import vaudio  # noqa: E402
vaudio.install()

_scf, _init = rl.set_config_flags, rl.init_window
HIDDEN = rl.FLAG_WINDOW_HIDDEN | rl.FLAG_WINDOW_ALWAYS_RUN | rl.FLAG_WINDOW_UNFOCUSED
rl.set_config_flags = lambda f: _scf((f & ~(rl.FLAG_VSYNC_HINT | rl.FLAG_MSAA_4X_HINT)) | HIDDEN)
rl.set_config_flags(0)
rl.init_window = lambda _w, _h, title: _init(540, 960, title)          # the picture is drawn off screen at W x H
rl.set_target_fps = (lambda f: lambda n: f(0))(rl.set_target_fps)

import settings as settings_mod  # noqa: E402
CFG = []
_sinit = settings_mod.Settings.__init__


def _settings(self, *x, **kw):
    _sinit(self, *x, **kw)
    for k, v in dict(debug_chase=True, fullscreen=False, show_fps=False, detail=2, character_detail=2, car_gloss=True,
                     dof=False, dof_k=0.0, smog=False, smog_level=0.0, weather=0, labels=False, shake=0.5,
                     vol_master=1.0, vol_sfx=0.8, vol_engine=0.55, vol_traffic=0.5, vol_ambient=0.5, vol_speech=0.9,
                     vol_radio=0.0, traffic=3, peds=4, lang=1, aggro=1, road_crews=True).items():
        self[k] = v                                  # in memory only
    CFG.append(self)


settings_mod.Settings.__init__ = _settings
settings_mod.Settings.save = lambda self, *a_, **k_: None

import audio as audio_mod  # noqa: E402
import radio as radio_mod  # noqa: E402
sim_clock = [100.0]


class _Time:
    """time module for the sound code: game time, not wall time (a captured frame takes much longer than 1/60 s)."""
    perf_counter = monotonic = time_ = staticmethod(lambda: sim_clock[0])

    def __getattr__(self, name):
        return getattr(time, name)


audio_mod.time = radio_mod.time = _Time()
_ainit = audio_mod.Audio.__init__
audio_mod.Audio.__init__ = lambda self, mute=False, **kw: _ainit(self, mute=False, **kw)

import main as M  # noqa: E402
if A.reel == "v03":
    M.Hud.draw = lambda *a_, **k_: None  # keep the cockpit layer, suppress the gameplay HUD
    import loadmusic
    loadmusic.CarRadioView.widget = lambda *a_, **k_: None
import actors  # noqa: E402
import bake  # noqa: E402
import buildinglod  # noqa: E402
import characters  # noqa: E402
import farview  # noqa: E402
import fx  # noqa: E402
import gl3d  # noqa: E402
import present as present_mod  # noqa: E402
import render  # noqa: E402
import selfie as selfie_mod  # noqa: E402
import weather as weather_mod  # noqa: E402
from missions.logic import Missions  # noqa: E402

import reels  # noqa: E402
from director import Director  # noqa: E402

D = Director(CFG, M)
D.guard = None
_guard_init = M.Guard.__init__


def _capture_guard(self, *args, **kwargs):
    _guard_init(self, *args, **kwargs)
    D.guard = self


M.Guard.__init__ = _capture_guard
D.reel = reels.get(A.reel)
D.out = OUT
random.seed(D.reel.seed)
if A.reel == "v03":
    import rig
    _board = rig.board

    def _cockpit_board(d, kind, x, y, h, color=1):
        # Replacing the car after main.py selects the cockpit makes the game
        # exit inside view. Reposition the already-selected Yugo instead.
        c = d.sim.car if d.sim.mode == "car" else None
        if c is None or c.kind != kind:
            return _board(d, kind, x, y, h, color)
        c.x, c.y, c.lx, c.ly, c.h = x, y, x, y, h
        c.az = d.world.level(x, y, 1e9)
        c.vx = c.vy = 0.0
        c.health = 100.0
        d.sim.safe = (x, y, h)
        return c

    rig.board = _cockpit_board
promo_hashes = {}
for source_ in sorted(os.listdir(HERE)):
    if source_.endswith(".py") or source_ == "music.json":
        with open(os.path.join(HERE, source_), "rb") as f_:
            promo_hashes[source_] = hashlib.sha256(f_.read()).hexdigest()

# ---------------------------------------------------------------- nothing but the city in the picture
Missions.enabled = property(lambda self: False, lambda self, v: None)
fx.Popups.draw = lambda self, *a_, **k_: None
fx.Gains.draw = lambda self, *a_, **k_: None
for name in ("draw_labels", "draw_players", "draw_waypoint", "draw_escape_markers", "draw_gate_markers"):
    setattr(M, name, lambda *a_, **k_: None)
M.wantedhud.draw_glow = lambda *a_, **k_: None
M.mall_mod.Mall.markers = lambda self, *a_, **k_: None

_wx = weather_mod.Weather.__init__


def _weather(self, *x, **kw):
    _wx(self, *x, **kw)
    D.wx = self


weather_mod.Weather.__init__ = _weather
_sf = selfie_mod.Selfie.__init__


def _selfie_init(self, root):
    _sf(self, root)
    self.root = os.path.join(tempfile.gettempdir(), "sk242_promo", "selfies")
    D.selfie = self


selfie_mod.Selfie.__init__ = _selfie_init

_su = bake.Streamer.update
bake.Streamer.update = lambda self, wanted, want_meshes, budget_ms=8.0, lite=(): _su(self, wanted, want_meshes, 80.0, lite)
render.Renderer.BUILD_BUDGET = 10 ** 6

_rd = render.Renderer.draw


def _render_draw(self, *a_, **k_):
    D.renderer = self
    _far(self)
    if not D.skip_draw or not hasattr(self, "_clip"):
        return _rd(self, *a_, **k_)
    return None


render.Renderer.draw = _render_draw
_in = render.Renderer._in


def _in_frame(self, x, z, rect, pad=6.0, gy=None):
    # the game culls birds as if they sat on the ground, which drops a flying one that the camera follows
    if getattr(D.shot, "small", False) and any(b.x == x and b.y == z for b in D.vars.get("flock", ())):
        return True
    return _in(self, x, z, rect, pad, gy)


render.Renderer._in = _in_frame

# ---------------------------------------------------------------- a wider, clearer city than the game draws in play
VIEW_FULL, VIEW_FAR, SPRITES = 800.0, 4500.0, 2500.0      # metres: full detail, far buildings, beyond which flat sprites
selfie_mod.VIEW = VIEW_FULL
_si = bake.Streamer.__init__
bake.Streamer.__init__ = lambda self, world, tex, max_ground=700, max_mesh=600: _si(self, world, tex, max_ground, max_mesh)
buildinglod.MAX_GROUPS = 3000
_far_src = textwrap.dedent(inspect.getsource(farview.FarView.draw)).replace("> 256", "> 6000").replace("budget_ms=1.0", "budget_ms=60.0")
_ns = {}
exec(compile(_far_src, "farview_promo", "exec"), farview.__dict__, _ns)
farview.FarView.draw = _ns["draw"]
_cp = buildinglod.Captures.prepare


def _captures(self, keys, budget_ms=0.6):
    for _ in range(12):                                    # the game spreads these out; a recording can wait for them
        self.next_capture = 0.0
        _cp(self, keys, 20.0)


buildinglod.Captures.prepare = _captures


def _far(self):
    if getattr(self, "far_keys", None) is not None:
        self.view_far, self.far_sprite = VIEW_FAR, SPRITES


_pf = render.Renderer.prepare_far
render.Renderer.prepare_far = lambda self, cam, H: (_far(self), _pf(self, cam, H))[1]

# shader edit: less aerial haze
hits = 0
for name_, val_ in list(vars(gl3d).items()):
    if isinstance(val_, str) and "dAir * 0.00185" in val_:
        setattr(gl3d, name_, val_.replace("dAir * 0.00185", "dAir * 0.00055"))
        hits += 1
if not hits:
    raise SystemExit("[promo] haze shader line not found")

# ---------------------------------------------------------------- the camera
VZ = {}                                                   # what the see-through look needs: this frame's camera, its shader
_chase = selfie_mod.Selfie.chase


def _camera(self, sim, world, dt):
    cam, rect = _chase(self, sim, world, dt)
    if D.cam is not None:
        pos, tgt, fov = D.cam
        cam = rl.Camera3D(rl.Vector3(pos[0], pos[1], pos[2]), rl.Vector3(tgt[0], tgt[1], tgt[2]),
                          rl.Vector3(0, 1, 0), fov, rl.CAMERA_PERSPECTIVE)
        self.cam = cam
        o = sim.car if sim.mode == "car" else sim.walker
        f = selfie_mod.VIEW * 1.35
        rect = (o.x - f, o.y - f, o.x + f, o.y + f)
    VZ["cam"] = cam
    return cam, rect


selfie_mod.Selfie.chase = _camera

# ---------------------------------------------------------------- the simulation
_update = actors.Sim.update


def _sim_update(self, dt, inp, steps):
    D.sim = self
    D.world = self.w
    inp = D.before(dt, inp)
    r = None if D.frozen else _update(self, dt, inp, steps)
    D.after(dt)
    sim_clock[0] += dt
    return r


actors.Sim.update = _sim_update
_particles = fx.Particles.update
fx.Particles.update = lambda self, dt: None if D.frozen else _particles(self, dt)          # bullet time
_close_guard = rl.window_should_close
rl.window_should_close = lambda: D.done

# ---------------------------------------------------------------- the picture
cap = {}
audio_chunks = []
_pend, _pact = present_mod.Present.end, present_mod.Present.activate


def _activate(self, w, h):
    _pact(self, w, h)
    self.dest = (0.0, 0.0, float(w), float(h))
    D.present = self


def _end(self, nearest, fxaa):
    if not cap:
        cap["full"] = rl.load_render_texture(W, H)
        cap["out"] = rl.load_render_texture(OUT_W, OUT_H)
        rl.set_texture_filter(cap["full"].texture, rl.TEXTURE_FILTER_BILINEAR)
    if self.stage == 1 and not D.hud:                # HUD layer: wipe it before it is laid over the world
        rl.end_blend_mode()
        rl.clear_background(rl.BLANK)
        rl.begin_blend_mode(rl.BLEND_CUSTOM_SEPARATE)
    etm = rl.end_texture_mode

    def into_capture():                               # present.end draws to the "window": give it our buffer instead
        etm()
        rl.begin_texture_mode(cap["full"])

    rl.end_texture_mode = into_capture
    try:
        _pend(self, nearest, True)
    finally:
        rl.end_texture_mode = etm
        etm()
    pcm = vaudio.mix(vaudio.SR // 60)
    if not D.recording:
        return
    D.abuf.append(pcm)
    D.acc += D.step()
    if D.acc < 0.999:
        return
    D.acc -= 1.0
    D.got += 1
    x = np.concatenate(D.abuf)                       # the frame's sound: sped up or slowed down with its picture
    D.abuf = []
    at = np.linspace(0, len(x) - 1, vaudio.SR // FPS)
    audio_chunks.append(np.stack([np.interp(at, np.arange(len(x)), x[:, c]) for c in range(x.shape[1])], 1).astype(x.dtype))
    n = D.frames
    D.frames += 1
    if D.frames % 150 == 0:
        print(f"[promo] {A.reel}: captured {D.frames} frames", flush=True)
    if D.frames > sum(round(s.dur * FPS) for s in D.reel.shots) + 90:         # a shot that never ends must not fill the disk
        D.errors.append(f"runaway: shot {D.i} is still going after {D.frames} frames")
        D.done = True
    if A.preview and n % 15:
        return
    if D.shot is not None and D.shot.paint:          # a 2D map instead of the game picture
        u = D.u
        D.shot.paint(D, (D.n - 1) / 60, u).save(os.path.join(OUT, f"f_{n:05d}.jpg"), quality=96, subsampling=0)
        return
    src_tex = _viz_pass() or cap["full"].texture
    rl.begin_texture_mode(cap["out"])
    rl.draw_texture_pro(src_tex, rl.Rectangle(0, 0, W, -H), rl.Rectangle(0, 0, OUT_W, OUT_H), rl.Vector2(0, 0), 0.0, rl.WHITE)
    rl.end_texture_mode()
    img = rl.load_image_from_texture(cap["out"].texture)
    a = np.frombuffer(rl.ffi.buffer(img.data, OUT_W * OUT_H * 4), np.uint8).reshape(OUT_H, OUT_W, 4)
    Image.fromarray(a[::-1, :, :3]).save(os.path.join(OUT, f"f_{n:05d}.jpg"), quality=96, subsampling=0)
    rl.unload_image(img)


_pbegin = present_mod.Present.begin
present_mod.Present.begin = lambda self, dof=False: _pbegin(self, True)       # keep the world's depth in a texture: the see-through look reads it

VIZ_FS = r"""#version 330
in vec2 fragTexCoord; out vec4 finalColor;
uniform sampler2D texture0;                 // the game picture
uniform sampler2D texture1;                 // its depth
uniform vec3 camPos, camFwd, camRight, camUp;
uniform float tanH, aspect, near, far, tm, p, reach, flipY;
uniform vec2 px;
uniform int look, how;
float lin(float d){ return 2.0 * near * far / (far + near - (2.0 * d - 1.0) * (far - near)); }
vec2 dv(vec2 uv){ return vec2(uv.x, 1.0 - uv.y); }
float zAt(vec2 uv){ float d = texture(texture1, dv(uv)).r; return d >= 0.99999 ? far * 2.0 : lin(d); }
vec3 posAt(vec2 uv, float z){
  vec2 n = uv * 2.0 - 1.0; n.y *= flipY;
  return camPos + camFwd * z + camRight * (n.x * aspect * tanH * z) + camUp * (n.y * tanH * z);
}
float hash(vec3 q){ q = fract(q * 0.3183099 + 0.1); q *= 17.0; return fract(q.x * q.y * q.z * (q.x + q.y + q.z)); }
float vnoise(vec3 x){
  vec3 i = floor(x), f = fract(x); f = f * f * (3.0 - 2.0 * f);
  return mix(mix(mix(hash(i), hash(i + vec3(1,0,0)), f.x), mix(hash(i + vec3(0,1,0)), hash(i + vec3(1,1,0)), f.x), f.y),
             mix(mix(hash(i + vec3(0,0,1)), hash(i + vec3(1,0,1)), f.x), mix(hash(i + vec3(0,1,1)), hash(i + vec3(1,1,1)), f.x), f.y), f.z);
}
float gridLine(vec2 g, float s){
  vec2 w = fwidth(g / s) * 1.2; vec2 a = abs(fract(g / s - 0.5) - 0.5) / max(w, vec2(1e-4));
  float l = 1.0 - min(min(a.x, a.y), 1.0);
  return l * (1.0 - smoothstep(0.25, 0.6, max(w.x, w.y)));
}
vec3 ramp(float t){                                           // depth colours: near warm, far cold
  t = clamp(t, 0.0, 1.0);
  return clamp(vec3(1.5 - abs(4.0 * t - 3.0), 1.5 - abs(4.0 * t - 2.0), 1.5 - abs(4.0 * t - 1.0)), 0.0, 1.0);
}
void main(){
  vec2 uv = fragTexCoord;
  vec3 beauty = texture(texture0, dv(uv)).rgb;
  float zc = zAt(uv);
  bool sky = zc > far * 1.5;
  vec3 P = posAt(uv, min(zc, far));
  vec2 e = px * 1.5;
  float zl = zAt(uv - vec2(e.x, 0.0)), zr = zAt(uv + vec2(e.x, 0.0)), zu = zAt(uv - vec2(0.0, e.y)), zd = zAt(uv + vec2(0.0, e.y));
  vec3 N = normalize(cross(posAt(uv + vec2(e.x, 0.0), zr) - posAt(uv - vec2(e.x, 0.0), zl), posAt(uv + vec2(0.0, e.y), zd) - posAt(uv - vec2(0.0, e.y), zu)) + 1e-6);
  float dz = max(max(abs(zl - zc), abs(zr - zc)), max(abs(zu - zc), abs(zd - zc))) / max(zc, 1.0);
  float edge = smoothstep(0.02, 0.08, dz);
  float nedge = smoothstep(0.35, 0.8, length(fwidth(N))) * (1.0 - edge);
  vec3 an = abs(N);
  vec2 g = an.y > 0.7 ? P.xz : (an.x > an.z ? P.zy : P.xy);
  float grid = gridLine(g, 1.0) * 0.3 + gridLine(g, 5.0) * 0.55 + gridLine(g, 25.0) * 0.7;
  float cont = gridLine(vec2(P.y, 0.0), 4.0);
  float lum = dot(beauty, vec3(0.3, 0.55, 0.15));
  vec3 viz;
  float fog = exp(-zc / (reach * 2.5));
  if (sky) {
    viz = mix(vec3(0.01, 0.03, 0.08), vec3(0.04, 0.12, 0.22), pow(1.0 - clamp(uv.y, 0.0, 1.0), 2.0));
  } else if (look == 1) {
    vec3 hc = ramp(1.0 - sqrt(clamp(zc / (reach * 1.6), 0.0, 1.0)));
    viz = hc * (0.25 + 0.75 * lum) * 0.95 + vec3(1.0) * (edge + nedge * 0.6) * 0.9 - vec3(grid * 0.18);
  } else if (look == 3) {                                       // neon: only the outlines, coloured by distance, on black
    viz = vec3(0.004, 0.006, 0.015) + ramp(1.0 - sqrt(clamp(zc / (reach * 1.6), 0.0, 1.0))) * (edge * 1.5 + nedge * 0.9 + grid * 0.07) * (0.5 + 0.5 * fog)
        + vec3(0.02, 0.03, 0.06) * lum;
  } else if (look == 2) {
    viz = mix(vec3(lum), vec3(0.2, 0.5, 0.9) * lum * 1.4, 0.8) * 0.8 + vec3(0.2, 0.8, 1.0) * (grid * 0.35 + edge * 0.9 + nedge * 0.5);
  } else {
    viz = vec3(0.012, 0.035, 0.085) + vec3(0.04, 0.10, 0.20) * lum * 1.6
        + vec3(0.1, 0.75, 1.0) * (grid * 0.45 + cont * 0.28) * fog + vec3(0.55, 0.95, 1.0) * (edge * 1.0 + nedge * 0.55);
  }
  float zm = sky ? reach * 1.25 : min(zc, reach * 1.25);
  float m = 1.0, band = 0.0;
  if (how == 0) {                                              // a wave from the camera outwards: game picture behind it
    float front = reach * 1.25 * p;
    float bw = max(2.0, reach * 0.02);
    m = 1.0 - smoothstep(front - bw * 0.5, front + bw * 0.5, zm);
    band = exp(-pow((zm - front) / bw, 2.0));
  } else if (how == 3) {                                       // a circle opening from the middle of the picture
    float r = length((uv - 0.5) * vec2(0.5625, 1.0)) * 1.75;
    float front = p * 1.1 - 0.02;
    m = 1.0 - smoothstep(front - 0.015, front + 0.015, r);
    band = exp(-pow((r - front) / 0.02, 2.0));
  } else if (how == 1) {                                       // a slanted line climbing the picture
    float s = uv.y * flipY * -0.5 + 0.5 + (uv.x - 0.5) * 0.15;
    float front = p * 1.3 - 0.15;
    m = 1.0 - smoothstep(front - 0.01, front + 0.01, 1.0 - s);
    band = exp(-pow(((1.0 - s) - front) / 0.012, 2.0));
  } else {                                                     // dissolving in noise fixed to the scene
    float n = sky ? vnoise(vec3(uv * 4.0, 1.0)) : vnoise(P * 0.022) * 0.65 + vnoise(P * 0.085) * 0.35;
    float front = p * 1.25 - 0.1;
    m = 1.0 - smoothstep(front - 0.03, front + 0.03, n);
    band = exp(-pow((n - front) / 0.03, 2.0)) * 0.8;
  }
  m = clamp(m, 0.0, 1.0);
  vec3 col = mix(viz, beauty, m);
  col += vec3(0.5, 0.95, 1.0) * band * (0.9 + grid * 1.2);
  finalColor = vec4(col, 1.0);
}
"""


def _viz_pass():
    """The current frame as a see-through visualisation (part or all of it), or None for the plain game picture."""
    v = getattr(D.shot, "viz", None)
    v = v(D.u) if v and "cam" in VZ else None
    pr = D.present
    if v is None or not getattr(pr, "depth", 0):
        return None
    look, how, p, reach = v
    if "sh" not in VZ:
        VZ["sh"] = rl.load_shader_from_memory(pr._VS, VIZ_FS)
        VZ["loc"] = {}
        VZ["rt"] = rl.load_render_texture(W, H)
    sh, loc = VZ["sh"], VZ["loc"]

    def put(name, val, kind):
        if name not in loc:
            loc[name] = rl.get_shader_location(sh, name)
        buf = rl.ffi.new({"f": "float *", "i": "int *", "v2": "float[2]", "v3": "float[3]"}[kind], val)
        rl.set_shader_value(sh, loc[name], buf, {"f": rl.SHADER_UNIFORM_FLOAT, "i": rl.SHADER_UNIFORM_INT, "v2": rl.SHADER_UNIFORM_VEC2,
                                                  "v3": rl.SHADER_UNIFORM_VEC3}[kind])
    cam = VZ["cam"]
    pos = np.array([cam.position.x, cam.position.y, cam.position.z])
    f = np.array([cam.target.x, cam.target.y, cam.target.z]) - pos
    f /= np.linalg.norm(f)
    r = np.cross(f, [0.0, 1.0, 0.0])
    r /= np.linalg.norm(r)
    u_ = np.cross(r, f)
    near, far = D.renderer._clip
    if not reach:                                          # a scene is as deep as the camera is far from what it looks at
        reach = min(700.0, max(60.0, 5.0 * float(np.linalg.norm(np.array([cam.target.x, cam.target.y, cam.target.z]) - pos))))
    for n_, a_ in (("camPos", pos), ("camFwd", f), ("camRight", r), ("camUp", u_)):
        put(n_, [float(x) for x in a_], "v3")
    put("tanH", float(math.tan(math.radians(cam.fovy) / 2)), "f")
    put("aspect", W / H, "f")
    put("near", float(near), "f")
    put("far", float(far), "f")
    put("tm", sim_clock[0], "f")
    put("p", float(p), "f")
    put("reach", float(reach), "f")
    put("flipY", VZ.get("flip", 1.0), "f")
    put("px", [1.0 / W, 1.0 / H], "v2")
    put("look", int(look), "i")
    put("how", int(how), "i")
    rl.begin_texture_mode(VZ["rt"])
    rl.begin_shader_mode(sh)
    if "dloc" not in VZ:
        VZ["dloc"] = rl.get_shader_location(sh, "texture1")
    rl.set_shader_value_texture(sh, VZ["dloc"], rl.Texture(pr.depth, W, H, 1, 19))
    rl.draw_texture_pro(cap["full"].texture, rl.Rectangle(0, 0, W, H), rl.Rectangle(0, 0, W, H), rl.Vector2(0, 0), 0.0, rl.WHITE)
    rl.end_shader_mode()
    rl.end_texture_mode()
    return VZ["rt"].texture


present_mod.Present.activate = _activate
present_mod.Present.end = _end


def _no_hard_exit(code=0):
    raise SystemExit(code)


os._exit = _no_hard_exit
t0 = time.time()
try:
    M.main()
except SystemExit as exc:
    if not D.done or exc.code not in (None, 0):
        D.errors.append(f"unexpected exit: {exc.code}")
except Exception:  # noqa: BLE001
    traceback.print_exc()
    D.errors.append("crash")
if audio_chunks:
    pcm = np.concatenate(audio_chunks)
    with wave.open(os.path.join(OUT, "game.wav"), "wb") as f:
        f.setnchannels(2)
        f.setsampwidth(2)
        f.setframerate(vaudio.SR)
        f.writeframes((np.clip(pcm, -1, 1) * 32767).astype("<i2").tobytes())
expected = sum(round(s.dur * FPS) for s in D.reel.shots)
if D.guard is not None and D.guard.errors:
    D.errors.append(f"game rendering errors: {D.guard.errors}")
if D.frames != expected or len(D.cuts) != len(D.reel.shots):
    D.errors.append(f"incomplete capture: {D.frames}/{expected} frames, {len(D.cuts)}/{len(D.reel.shots)} shots")
with open(os.path.join(OUT, "meta.json"), "w", encoding="utf-8") as f:
    json.dump(dict(reel=A.reel, frames=D.frames, fps=FPS, cuts=D.cuts, errors=D.errors, preview=A.preview,
                   revision=capture_revision, tracked_changes=capture_changes,
                   end_revision=git_info("rev-parse", "HEAD"), end_tracked_changes=git_info("status", "--short", "--untracked-files=no"),
                   world=A.world or "default", scale=A.scale, track=D.reel.music, promo_sha256=promo_hashes), f, ensure_ascii=False, indent=2)
print(f"[promo] {A.reel}: {D.frames} frames in {time.time() - t0:.0f}s -> {OUT}; errors: {D.errors or 'none'}")
sys.stdout.flush()
if D.errors:
    raise SystemExit(1)
