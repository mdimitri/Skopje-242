"""Repeatable frame profiler for the game (no game code is changed; everything is wrapped from outside).

  python tools/perf.py --mode car  --frames 600                                # driving (the --test autopilot), top-down view
  python tools/perf.py --mode car  --view chase                                # driving, 3rd-person (chase) view
  python tools/perf.py --mode foot --frames 600                                # on foot
  The game's own settings.json is used (resolution, detail, AA, ...); --size 1920x1080 overrides the window only.
  add --prof for a cProfile of the measured frames, --audio to include audio, --tag name for the output file

Add --trace for exclusive frame-level spans and --gpu for an OpenGL timestamp diagnostic.

Vsync is switched off and the frame rate is not capped, so the numbers are what the machine can do.
Writes logs/perf_<tag>.json and prints a summary: frame ms (mean, median, p95, worst), fps, process CPU use
(cores busy = CPU seconds / wall seconds), per-subsystem ms, draw calls per frame and, with --prof, the top functions."""
import argparse
from contextlib import contextmanager
import cProfile
import json
import math
import os
import pstats
import statistics
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
sys.path.append(os.path.join(ROOT, "tools"))

ap = argparse.ArgumentParser()
ap.add_argument("--mode", default="car", choices=("car", "foot"))
ap.add_argument("--frames", type=int, default=600)
ap.add_argument("--warm", type=int, default=120, help="first frames left out of the statistics (loading, first streaming)")
ap.add_argument("--world", default="")
ap.add_argument("--hdr-adapt", action="store_true", help="enable simulated HDR adaptation in memory")
ap.add_argument("--reconstruct", action="store_true", help="enable V2 temporal reconstruction in memory")
ap.add_argument("--size", default="", help="window size; default: the resolution in settings.json")
ap.add_argument("--view", default="top", choices=("top", "chase", "heli"), help="top-down, chase, or airborne helicopter")
ap.add_argument("--boulevard", action="store_true", help="script the Aerodrom to Novo Lisice chase camera drive")
ap.add_argument("--vardar", action="store_true", help="fly downstream over the central Vardar bridges")
ap.add_argument("--adaptive", action="store_true", help="use the game's live traffic and pedestrian detail scaler")
ap.add_argument("--stream-flight",action="store_true",help="sweep the helicopter across 600 m of streamed chunks and return")
ap.add_argument("--stress", action="store_true", help="1080p by default, maximum traffic and pedestrians, widest zoom, explosion during capture")
ap.add_argument("--hour", default="")
ap.add_argument("--dof", type=float, default=0.0, help="depth of field strength (1 = 100%%) in the chase view; 0 = off")
ap.add_argument("--no-dof", action="store_true", help="turn off depth of field for a matched graphics diagnostic")
ap.add_argument("--prof", action="store_true")
ap.add_argument("--trace", action="store_true", help="save frame-level exclusive timings and worker telemetry")
ap.add_argument("--gpu", action="store_true", help="record a separate OpenGL timestamp diagnostic (adds batch flushes)")
ap.add_argument("--windowed", action="store_true", help="force windowed mode for comparable captures")
ap.add_argument("--background", action="store_true", help="run in a hidden window without taking focus")
ap.add_argument("--audio", action="store_true", help="include audio device and mixer work")
ap.add_argument("--tag", default="")
ap.add_argument("--survey", action="store_true", help="capture five lighting states, invalidates timing")
ap.add_argument("extra", nargs="*", help="more arguments for main.py (after --)")
a = ap.parse_args()
if a.boulevard and (a.view != "chase" or a.mode != "car" or a.survey):
    ap.error("--boulevard requires --mode car --view chase without --survey")
if a.survey and a.frames < 395:
    ap.error("--survey requires at least 395 frames")
if a.vardar and (a.view != "heli" or a.stream_flight or a.survey):
    ap.error("--vardar requires --view heli without --stream-flight or --survey")
if a.stream_flight and a.view != "heli":
    ap.error("--stream-flight requires --view heli")
a.trace = a.trace or a.gpu or a.stream_flight
if not 1 <= a.warm < a.frames:
    ap.error("--warm must be at least 1 and smaller than --frames")
tag = a.tag or (a.mode + ("_" + a.view if a.view != "top" else ""))
if a.stress:
    a.size = a.size or "1920x1080"
    os.environ["SK242_TEST_BOOM"] = str(a.warm + max(1, (a.frames - a.warm) // 3))

game = ["main.py", "--test", str(a.frames)]
os.environ["SK242_PERF_KEEP_MODE"] = "1"
os.environ["SK242_PERF_ADAPTIVE"] = "1" if a.adaptive else "0"
if not a.audio:
    game.append("--mute")
if a.size:
    game += ["--size", a.size]
if a.world:
    game += ["--world", a.world]
if a.hour:
    game += ["--hour", a.hour]
if a.mode == "car" or a.view == "heli":
    game += ["--car"]
else:
    game += ["--walker"]
if a.stress:
    game += ["--zoom", "0.35"]
game += a.extra
sys.argv = game
os.chdir(ROOT)

import gpu_choice  # noqa: E402
gpu_choice.prepare()  # relaunch before installing the profiler and catching SystemExit

import pyray as rl  # noqa: E402
from perf_gl import GpuTimeline  # noqa: E402
try:
    import fastrl  # noqa: F401,E402  (the game swaps pyray functions for raw ones on import: wrap after that)
except ImportError:
    pass

_scf = rl.set_config_flags
background = (rl.FLAG_WINDOW_HIDDEN | rl.FLAG_WINDOW_ALWAYS_RUN | rl.FLAG_WINDOW_UNFOCUSED) if a.background else 0
rl.set_config_flags = lambda f: _scf((f & ~rl.FLAG_VSYNC_HINT) | background)
_stf = rl.set_target_fps
rl.set_target_fps = lambda n: _stf(0)

import settings as settings_mod  # noqa: E402
_sinit = settings_mod.Settings.__init__
effective_settings = {}
def _settings(self, *x, **kw):
    _sinit(self, *x, **kw)
    self["debug_chase"] = a.view in ("chase", "heli")  # in memory only, settings.json is not written
    if a.hdr_adapt:
        self['hdr_adapt'] = True
    if a.reconstruct:
        self["reconstruct"] = True
    if a.stress:
        self["traffic"] = self["peds"] = len(settings_mod.DENSITY) - 1
    if a.windowed or a.background:
        self["fullscreen"] = False
    if a.no_dof:
        self["dof"] = False
    elif a.dof > 0:
        self["dof"], self["dof_k"] = True, a.dof
    if not effective_settings:
        effective_settings.update({k: self[k] for k in ("resolution", "reconstruct", "hdr_adapt", "scale", "aa", "detail", "fullscreen",
                                                        "smog", "traffic", "peds", "dof", "dof_k", "time_speed")})
settings_mod.Settings.__init__ = _settings

import main as M  # noqa: E402

from vehicles import HELI

_sim_update = M.Sim.update
population = {}


def _survey_phase():
    return min(4, max(0, (state["n"] - (state["ready"] or 0) - 121) // 55))


if a.survey:
    import weather

    def _survey_weather(self, *args, **kwargs):
        self.cloud, self.rain, self.wetness = (1., .85, 1.) if _survey_phase() >= 3 else (0., 0., 0.)

    weather.Weather.update = _survey_weather
    os.makedirs("output/v2", exist_ok=True)


def _scenario_update(self, dt, inp, steps):
    if a.view == "heli":
        if self.mode == "car" and self.car.kind != HELI:
            car = self.car
            car.kind = HELI
            car.az = self.w.ground_y(car.x, car.y) + 85
            car.vx = car.vy = 0.0
            car.vz, car.rpm = 0.0, 1.0
        # Hover over the same traffic catchment and keep the normal chase camera.
        inp = dict(inp, throttle=0.0, steer=0.0, run=False, handbrake=False)
    elif a.mode == "foot" and a.view == "chase":
        inp = dict(inp, run=True)
    if a.survey and a.view == "chase" and a.mode == "car":
        inp = dict(inp, throttle=0., steer=0., handbrake=True)
    result = _sim_update(self, dt, inp, steps)
    if a.boulevard:
        # Keep the camera path independent of frame time and collisions.
        if not hasattr(_scenario_update, "road"):
            names = ("Булевар Јане Сандански", "Булевар Видое Смилевски Бато")
            points = {(x,y) for road in self.w.roads if road["name"] in names and road["w"] > 8
                      and road["pts"][0][0] < road["pts"][-1][0] for x,y in road["pts"]
                      if 3000 < x < 4130 and abs(y - (1317 + (x-3160)*.757 if x < 3574 else 1365 + (x-3160)*.63)) < 14}
            _scenario_update.road = sorted(points)
            _scenario_update.frame = 0
        points = _scenario_update.road
        x = 3070 + 909 * max(0, _scenario_update.frame-a.warm) / max(1, a.frames-a.warm-1)
        _scenario_update.frame += 1
        i = next(i for i, point in enumerate(points) if point[0] > x)
        u, v = points[i-1]
        dx, dy = points[i][0]-u, points[i][1]-v
        car = self.car
        car.x, car.y = x, v+(x-u)*dy/dx
        car.h = math.atan2(dy, dx)
        car.az = self.w.ground_y(x, car.y)
        car.vx = car.vy = car.vz = 0.
        cur["boulevard_position"] = [car.x,car.y]
    if a.vardar and self.mode == "car":
        # Interpolate the river centreline with a continuous camera heading.
        from scipy.interpolate import CubicSpline
        if not hasattr(_scenario_update, "river"):
            points = [(150,-406), (250,-182), (350,-27), (450,72), (550,134),
                      (700,194), (850,247), (950,257), (1100,246)]
            distance = [0.]
            for p, q in zip(points, points[1:]):
                distance.append(distance[-1] + math.dist(p, q))
            _scenario_update.river = CubicSpline(distance, points)
            _scenario_update.frame = 0
        path = _scenario_update.river
        s = path.x[-1] * max(0, _scenario_update.frame-a.warm) / max(1, a.frames-a.warm-1)
        _scenario_update.frame += 1
        car = self.car
        car.x, car.y = map(float, path(s))
        dx, dz = path(s, 1)
        car.h = math.atan2(dz, dx)
        car.az = self.w.ground_y(car.x, car.y) + 85.
        car.vz = car.vx = car.vy = 0.
        cur["flight_position"] = [car.x, car.az, car.y]
    if a.stream_flight and self.mode=="car":
        car = self.car
        if not hasattr(_scenario_update,"start"):
            _scenario_update.start = (car.x,car.y)
            _scenario_update.frame = 0
        x,z = _scenario_update.start
        phase = min(1.,_scenario_update.frame/max(1,a.frames-1))
        _scenario_update.frame += 1
        car.x = x + (1.-abs(2.*phase-1.))*(-600. if x>0 else 600.)
        car.y = z
        car.h = 3.14159265 if (phase<.5)==(x>0) else 0.
        car.az = self.w.ground_y(car.x,z)+105.
        car.vz = car.vx = car.vy = 0.
        cur["flight_position"] = [car.x,car.az,z]
    if a.survey:
        self.clock.hour = (13., 20., 23., 13., 23.)[_survey_phase()]
    population.update(cars=len(self.traffic.cars), car_target=self.traffic.target,
                      pedestrians=len(self.peds.list), pedestrian_target=self.peds.target)
    cur["scenario"] = dict(population, mode=self.mode,
                           airborne=a.view == "heli" and self.mode == "car"
                           and self.car.kind == HELI and self.car.alive and self.car.air)
    return result


M.Sim.update = _scenario_update

frames, cur = [], {}
exclusive, span_path, scopes = {}, [], []
worker = {}
gpu = None
gpu_error = None


@contextmanager
def span(name):
    if not a.trace:
        yield
        return
    span_path.append(name)
    key = "/".join(span_path)
    scope = [time.perf_counter_ns(), 0]
    scopes.append(scope)
    try:
        yield
    finally:
        elapsed = time.perf_counter_ns() - scope[0]
        exclusive[key] = exclusive.get(key, 0) + elapsed - scope[1]
        scopes.pop()
        span_path.pop()
        if scopes:
            scopes[-1][1] += elapsed


import frame_native
calls = {"draw": 0}


def draw_count():
    return calls["draw"] + (frame_native.driver.calls if frame_native.driver else 0)

import raylib  # noqa: E402  (hot loops call the raw cffi functions directly)
from renderer_v2.shadows import ActorRanges
for mod, names in ((ActorRanges, ("submit",)), (rl, ("draw_model", "draw_mesh", "draw_model_ex", "draw_mesh_instanced")), (raylib, ("DrawModel", "DrawMesh", "DrawModelEx", "DrawMeshInstanced", "rlDrawVertexArray", "rlDrawVertexArrayInstanced", "rlDrawVertexArrayElements"))):
    for nm in names:
        f0 = getattr(mod, nm)
        def wrap(*x, _f=f0):
            calls["draw"] += 1
            return _f(*x)
        setattr(mod, nm, wrap)

orig_run = M.Guard.run
errors = {}
def run(self, nm, fn, *x, **kw):
    t0 = time.perf_counter()
    e0 = self.errors.get(nm, 0)
    c0 = draw_count()
    try:
        if a.gpu and nm in ("stream", "sun", "nightprep"):
            timeline = gpu_timeline()
            if timeline is not None:
                timeline.mark("before " + nm)
        with span(nm):
            result = orig_run(self, nm, fn, *x, **kw)
        if gpu is not None and nm in ("stream", "sun", "nightprep", "render"):
            gpu.mark("scene" if nm == "render" else nm)
        return result
    finally:
        cur[nm] = cur.get(nm, 0.0) + (time.perf_counter() - t0) * 1000
        if draw_count() != c0:
            cur["calls_" + nm] = cur.get("calls_" + nm, 0) + draw_count() - c0
        if self.errors.get(nm, 0) != e0:
            errors[nm] = errors.get(nm, 0) + 1          # a subsystem raised: the numbers are not valid (see logs/game.log)
M.Guard.run = run

def _sub(modname, cls, meth):
    """Time one method as its own row ('render._actors' ...), draw calls included."""
    try:
        C = getattr(__import__(modname, fromlist=[cls]), cls)
        f0 = getattr(C, meth)
    except (ImportError, AttributeError):
        if a.trace:
            raise
        return
    tagn = f"{modname}.{cls}.{meth}" if meth == "update" else f"{modname}.{meth}"
    def w(*x, **kw):
        t0, c0 = time.perf_counter(), draw_count()
        try:
            if gpu is not None and modname == "present" and meth == "end":
                gpu.mark("overlays")
            with span(tagn):
                result = f0(*x, **kw)
            if a.trace and modname == "trafficproc" and x[0].ok:
                worker.update(compute_ms=x[0].ms, wait_ms=x[0].wait_ms)
            return result
        finally:
            cur[tagn] = cur.get(tagn, 0.0) + (time.perf_counter() - t0) * 1000
            cur["calls_" + tagn] = cur.get("calls_" + tagn, 0) + draw_count() - c0
    setattr(C, meth, w)
for spec in (("render", "Renderer", "_actors"), ("render", "Renderer", "_decals"), ("render", "Renderer", "_overview"),
             ("bake", "Streamer", "_load_meshes"), ("bake", "Streamer", "_bake"),
             ("night", "Night", "draw"),
             ("actors", "Traffic", "update"), ("actors", "Peds", "update"), ("trafficproc", "TrafficProc", "step")):
    _sub(*spec)

if a.trace:
    for module, cls, methods in (
        ("render", "Renderer", "_collect_models _visible_meshes _shadow_batch _proj_shadow _shots _balls"),
        ("present", "Present", "activate begin ui_layer end"),
        ("selfie", "Selfie", "sky haze overlay"),
        ("poi", "Pois", "draw"), ("fx", "Particles", "draw update"),
        ("bake", "Streamer", "_evict _flush_decals _retree _tree_models _ground_model"),
        ("renderer_v2.upload", "Upload", "advance"),
        ("renderer_v2.grass_stream", "GrassStream", "poll request"),
        ("actors", "Sim", "_dispatch _parked _traffic_crashes _swing_tick"),
        ("actors", "Walker", "update"), ("clock", "GameClock", "update"),
        ("stations", "Stations", "update"), ("services", "Services", "update"),
        ("services", "Services", "_graph _nearest_node _to route _spawn_vehicle"),
        ("night", "Night", "_beam _glow _seen"),
        ("lightmap", "LightMap", "render overlay windows"),
        ("render", "Batch", "flush"),
        ("render", "Renderer", "_draw_vehicle_models _draw_ped_models _wheels _moving_part"),
        ("renderer_v2.motion", "Motion", "draw"),
        ("renderer_v2.traffic_batch", "TrafficBatch", "add flush"),
        ("renderer_v2.submission", "City", "draw"),
        ("renderer_v2.shadows", "Atlas", "actors"),
        ("buildinglod", "Captures", "_capture"),
        ("chaos", "Chaos", "update"), ("transit", "Transit", "update _people _spawn _lane step_bus grids _drive _candidates"),
        ("compounds", "Compounds", "update"), ("kids", "Kids", "update"),
        ("dogs", "Dogs", "update"), ("birds", "Birds", "update"),
        ("rentals", "Rentals", "update"), ("works", "Works", "update"),
        ("projectiles", "Projectiles", "update"), ("trains", "Trains", "update draw"),
        ("signals", "Signals", "update draw"), ("audio", "Audio", "update"),
    ):
        for method in methods.split():
            _sub(module, cls, method)

import gc  # noqa: E402
_gc_t = [0.0]
def _gccb(phase, info):
    if phase == "start":
        _gc_t[0] = time.perf_counter()
    else:
        k = f"gc{info['generation']}"
        cur[k] = cur.get(k, 0.0) + (time.perf_counter() - _gc_t[0]) * 1000      # (also counted inside the subsystem it hit)
gc.callbacks.append(_gccb)

prof = cProfile.Profile() if a.prof else None
state = {"n": 0, "t": None, "w0": None, "c0": None, "c1": None, "ready": None, "f0": 0}
_log0 = M.log
def _log(msg):
    if "[game] ready" in str(msg) and state["ready"] is None:
        state["ready"] = state["n"]                  # --warm counts frames from here: the loading screen draws frames too
        state["startup_s"] = time.perf_counter() - t_start
    return _log0(msg)
M.log = _log
_bd = rl.begin_drawing
_close = rl.close_window


def gpu_timeline():
    global gpu, gpu_error
    if a.gpu and state["ready"] is not None and state["w0"] is not None:
        if gpu is None and gpu_error is None:
            try:
                from perf_gl import GpuTimeline
                gpu = GpuTimeline()
            except RuntimeError as exc:
                gpu_error = str(exc)
        if gpu is not None and gpu.marks is None:
            gpu.collect()
            gpu.start()
        return gpu
    return None


def begin_drawing():
    timeline = gpu_timeline()
    if timeline is not None:
        timeline.mark("before scene")
    return _bd()


def close_window():
    if gpu is not None:
        gpu.collect(wait=True)
    if prof:
        prof.disable()
    return _close()


rl.begin_drawing = begin_drawing
rl.close_window = close_window
_ed = rl.end_drawing
def end_drawing():
    global cur
    t0 = time.perf_counter()
    if gpu is not None:
        gpu.finish(cur)
    if a.survey and state["ready"] is not None and state["n"]-state["ready"] in (173, 228, 283, 338, 393):
        rl.take_screenshot(f"output/v2/{os.path.basename(tag)}-{_survey_phase()}.png")
    with span("swap"):
        r = _ed()
    t1 = time.perf_counter()
    if a.trace:
        # Windows thread CPU time advances in coarse ticks. Compare frame
        # groups, keeping these counters out of the exclusive span rankings.
        thread, process = time.thread_time(), time.process_time()
        if "thread" in state:
            cur["cpu_ms"] = dict(window=(thread - state["thread"]) * 1000,
                                 process=(process - state["process"]) * 1000)
        state["thread"], state["process"] = thread, process
    cur["swap"] = (t1 - t0) * 1000
    if state["t"] is not None:
        cur["frame"] = (t1 - state["t"]) * 1000
        cur["calls"] = draw_count()
        if a.trace:
            cur["exclusive_ms"] = {k: v / 1e6 for k, v in exclusive.items()}
            cur["worker_ms"] = dict(worker)
        frames.append(cur)
    state["t"] = t1
    cur = {}
    exclusive.clear()
    worker.clear()
    calls["draw"] = 0
    if frame_native.driver:
        frame_native.driver.calls = 0
    state["n"] += 1
    if state["ready"] is not None and state["n"] == state["ready"] + a.warm:
        state["f0"] = len(frames)
        state["w0"], state["c0"] = time.perf_counter(), time.process_time()
        if prof:
            prof.enable()
    elif state["w0"] is not None:
        state["c1"] = time.process_time()
    return r
rl.end_drawing = end_drawing

def _no_hard_exit(code=0):
    raise SystemExit(code)                   # the game ends --test with os._exit, which would skip the summary below
os._exit = _no_hard_exit

t_start = time.perf_counter()
exit_code = 0
previous_power = None
if sys.platform == "win32":
    # Scripted drives produce no input. Display idle can send a laptop into
    # Modern Standby during the capture, even with the GL context active.
    import ctypes
    execution_state = ctypes.windll.kernel32.SetThreadExecutionState
    execution_state.restype = ctypes.c_uint
    execution_state.argtypes = [ctypes.c_uint]
    previous_power = execution_state(0x80000003)  # continuous, system and display required
    if not previous_power:
        print("[perf] Could not request an awake display during capture")
try:
    M.main()
except SystemExit as exc:
    exit_code = exc.code or 0                # still print what was measured on an early exit
finally:
    if previous_power:
        execution_state(previous_power | 0x80000000)
    if prof:
        prof.disable()
F = frames[state["f0"]:] if state["w0"] is not None else []
if not F:
    raise SystemExit(f"[perf] no gameplay frames measured after warm-up (game exit: {exit_code})")
ft = [f["frame"] for f in F]
wall = sum(ft) / 1000.0
cpu = state["c1"] - state["c0"]
keys = sorted({k for f in F for k in f if isinstance(f[k], (int, float)) and k != "frame"})
sub = {k: round(sum(f.get(k, 0.0) for f in F) / max(1, len(F)), 2) for k in keys}
q = sorted(ft)
vehicle_mode = a.mode == "car" or a.view == "heli"
expected_mode = "car" if vehicle_mode else "foot"
scene_frames = [f["scenario"] for f in F if "scenario" in f]
valid_scene = len(scene_frames) == len(F) and all(
    scene["mode"] == expected_mode and (a.view != "heli" or scene["airborne"]) for scene in scene_frames)
if not valid_scene:
    errors["scenario"] = "The requested player mode or airborne helicopter did not persist for the capture"
out = dict(tag=tag, mode=a.mode, view=a.view, size=a.size or "settings", renderer=gpu_choice.active, render_path=M.renderer_v2.ACTIVE,
           settings=effective_settings, world=a.world, frames=len(F), hour=a.hour, audio=a.audio, adaptive=a.adaptive,
           startup_s=round(state["startup_s"], 2), complete=len(F) >= a.frames - a.warm and not exit_code,
           frame_ms=dict(mean=round(statistics.mean(ft), 2), median=round(statistics.median(ft), 2),
                         p95=round(q[int(len(q) * 0.95) - 1], 2),
                         p99=round(q[int(len(q) * 0.99) - 1], 2), worst=round(q[-1], 2)),
           over_60hz_budget=sum(t > 1000. / 60 for t in ft),
           fps=round(1000.0 / statistics.mean(ft), 1), cores_busy=round(cpu / wall, 2) if wall > 0 else None,
           cpu_count=os.cpu_count(), errors=errors, per_frame=sub)
if a.boulevard:
    out["route"] = "Aerodrom to Novo Lisice"
if a.vardar:
    out["route"] = "Centar along Vardar"
if scene_frames:
    out["population"] = {key: [min(s[key] for s in scene_frames), max(s[key] for s in scene_frames)]
                         for key in population}
if a.survey:
    out["timing_invalid"] = "Screenshot readback and forced weather transitions"
if a.trace or a.gpu:
    out.update(warm=a.warm, arguments=game[1:], gpu_error=gpu_error, samples=F)
med = statistics.median(ft)
out["hitches"] = [dict(frame=i, ms=round(f["frame"], 1), top=sorted(((k, round(v, 1)) for k, v in f.items() if isinstance(v, (float, int)) and k != "frame" and not k.startswith("calls")), key=lambda kv: -kv[1])[:4])
                  for i, f in enumerate(F) if f["frame"] > max(2.5 * med, med + 25.0)][:40]
if prof:
    os.makedirs(os.path.join(ROOT, "logs"), exist_ok=True)
    prof.dump_stats(os.path.join(ROOT, "logs", f"perf_{tag}.prof"))      # for pstats / snakeviz: callers, call graph
    st = pstats.Stats(prof)
    rows = sorted(st.stats.items(), key=lambda kv: -kv[1][2])[:45]
    out["top_tottime"] = [(f"{os.path.basename(k[0])}:{k[1]} {k[2]}", v[1], round(v[2] * 1000 / max(1, len(F)), 3), round(v[3] * 1000 / max(1, len(F)), 3)) for k, v in rows]
os.makedirs(os.path.join(ROOT, "logs"), exist_ok=True)
path = os.path.join(ROOT, "logs", f"perf_{tag}.json")
json.dump(out, open(path, "w"), indent=1, ensure_ascii=False)
print(f"[perf] {tag}: {out['frames']} frames  mean {out['frame_ms']['mean']} ms  median {out['frame_ms']['median']}  "
      f"p95 {out['frame_ms']['p95']}  worst {out['frame_ms']['worst']}  = {out['fps']} fps  cores busy {out['cores_busy']} of {os.cpu_count()}")
print("[perf] per frame (ms, calls = draw calls):", ", ".join(f"{k} {v}" for k, v in sorted(sub.items(), key=lambda kv: -kv[1]) if v >= 0.05))
if prof:
    print("[perf] top functions (calls, own ms/frame, total ms/frame):")
    for r in out["top_tottime"][:30]:
        print(f"   {r[2]:8.3f} {r[3]:8.3f} {r[1]:8d}  {r[0]}")
for h in out["hitches"][:8]:
    print(f"[perf] hitch frame {h['frame']}: {h['ms']} ms  " + ", ".join(f"{k} {v}" for k, v in h["top"]))
if errors:
    print(f"[perf] WARNING: subsystems failed during the run {errors} - see logs/game.log; these numbers are NOT valid")
print("[perf] wrote", path)
if errors or not out["complete"]:
    raise SystemExit(1)
