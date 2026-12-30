"""Dense-traffic, day-night cycle CPU + GPU profiler for Skopje 242.

Wraps the game from outside (zero game code modifications required for baselines):
- Loads the real baked Skopje world with maximum traffic & pedestrian density (3.0x) and max detail.
- Warms up at peak rush hour (17:30) until traffic and pedestrians densify.
- Cycles through a full 24-hour day-night cycle over at least --duration wall-clock seconds (default 12s).
- Records per-frame exclusive CPU spans, draw call counters, worker IPC compute/wait + worker CPU time,
  OpenGL GL_TIMESTAMP pass intervals (--gpu), live nvidia-smi GPU telemetry, cProfile (--prof),
  and optional day/dusk/night reference screenshots (--shots).
"""
import argparse
from contextlib import contextmanager
import cProfile
import math
import ctypes
import hashlib
import json
import os
import pstats
import statistics
import subprocess
import sys
import threading
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
sys.path.append(os.path.join(ROOT, "tools"))

ap = argparse.ArgumentParser()
ap.add_argument("--world", default=os.path.join(ROOT, "data", "cache", "world"))
ap.add_argument("--res", default="1920x1080", help="internal render resolution (e.g. 1920x1080 or 3840x2160)")
ap.add_argument("--view", default="chase", choices=("chase", "top", "inside"), help="3rd-person chase, top-down, or in-car cockpit view")
ap.add_argument("--mode", default="car", choices=("car", "foot"))
ap.add_argument("--weather", default="", choices=("", "clear", "cycle", "rain"), help="optional weather override")
ap.add_argument("--duration", type=float, default=12.0, help="measured day-night cycle wall-clock duration in seconds")
ap.add_argument("--warm", type=int, default=240, help="minimum warmup frames before waiting for traffic densification")
ap.add_argument("--warm-max", type=int, default=420, help="maximum warmup frames")
ap.add_argument("--aa", type=int, default=1, help="AA mode index (0=off, 1=MSAA4x, 2=FXAA, 3=MSAA4x+FXAA)")
ap.add_argument("--dof", type=int, default=1, help="1=DOF on (strength 1.0), 0=DOF off")
ap.add_argument("--gpu", action="store_true", help="enable OpenGL GL_TIMESTAMP GPU pass timings")
ap.add_argument("--prof", action="store_true", help="enable cProfile during the measured window")
ap.add_argument("--mute", action="store_true", help="no sound system at all (default: the game mixes its sounds at volume 0)")
ap.add_argument("--shots", default="", help="prefix for day/dusk/night PNGs or two per route during settling")
ap.add_argument("--session", action="store_true", help="gameplay session instead of the day-night sweep: 4 districts, each by day (13:00) and night (22:00); on foot the player walks, runs and fires")
ap.add_argument("--seg", type=float, default=6.0, help="--session: measured seconds per district and time of day")
ap.add_argument("--settle", type=float, default=4.0, help="--session: seconds left out after each jump to a new district")
ap.add_argument("--own", action="store_true", help="keep the graphics options of settings.json (only resolution, traffic and pedestrians are forced)")
ap.add_argument("--hidden", action="store_true", help="hidden window, no focus taken")
ap.add_argument("--tag", required=True, help="output tag -> logs/bench_<tag>.json")
ap.add_argument("--routes", action="store_true", help="1080p chase stress routes with traffic, flight and walking")
ap.add_argument("--realtime", action="store_true", help="drive route controls and Sim.update from elapsed time at 60 ticks/s")
ap.add_argument("--trace-workers", action="store_true", help="time each traffic batch once, including worker thread CPU and coasting loss")
ap.add_argument("--camera-track", help="replay the cameras of a matching real-time route log over live gameplay, for visual diagnostics")
ap.add_argument("--seed", type=int, default=1, help="game simulation seed (live worker scheduling still varies)")
ap.add_argument("--jane-flight", action="store_true", help="run just the westbound Novo Lisice to Tri Biseri flight")
ap.add_argument("--trace-skyline", action="store_true", help="trace fine building reads, publication and main-view ownership")
ap.add_argument("--preload-skyline", help="diagnostic only: prepare the referenced route's fine skyline arrays at startup")
ap.add_argument("--flight-qa", action="store_true", help="compare live and full-source building passes, invalidates timing")
ap.add_argument("--lean", action="store_true", help="measure frame times without pass wrappers, GPU polling or draw counters")
a = ap.parse_args()
a.routes |= a.jane_flight
a.trace_skyline |= bool(a.preload_skyline)
if a.trace_skyline and not (a.realtime and a.routes):
    ap.error("skyline traces require real-time routes")
if a.realtime and not a.routes:
    ap.error("--realtime requires --routes or --jane-flight")
if a.camera_track and not a.realtime:
    ap.error("--camera-track requires --realtime")
if a.realtime and a.flight_qa:
    ap.error("offline full-mesh comparisons interrupt the real-time clock")
if a.trace_workers:
    os.environ["SK242_BENCH_STEPS"] = "1"
if a.flight_qa and not (a.shots and a.jane_flight):
    ap.error("--flight-qa requires --shots and --jane-flight")
if a.lean and (a.gpu or a.prof):
    ap.error("--lean cannot be mixed with profiling")
if a.routes:
    if a.mode != "car" or a.view != "chase":
        ap.error("--routes starts in chase view by car")
    a.session = True

rw, rh = (int(v) for v in a.res.lower().split("x"))

game = ["main.py", "--test", "30000", "--world", os.path.abspath(a.world), "--hour", "17.5", "--seed", str(a.seed)]
os.environ["SK242_PERF_KEEP_MODE"] = "1"
if a.view == "inside":
    os.environ["SK242_TEST_COCKPIT"] = "1"
if a.weather:
    game.extend(["--weather", a.weather])
if a.mute:
    game.append("--mute")
if a.mode == "car":
    game.append("--car")
else:
    game.append("--walker")
sys.argv = game
os.chdir(ROOT)

import gpu_choice  # noqa: E402
gpu_choice.prepare()

import pyray as rl  # noqa: E402
from perf_gl import GpuTimeline  # noqa: E402
try:
    import fastrl  # noqa: F401,E402
except ImportError:
    pass
_open_audio = rl.init_audio_device                # after fastrl, which replaces the pyray names


def _open_audio_silent():
    """The game does all its sound work (--mute would skip it), but nothing is heard: people use the PC meanwhile."""
    _open_audio()
    rl.set_master_volume(0.0)
    if rl.get_master_volume() > 0.0:
        print("[bench] cannot silence the game, stopping", flush=True)
        os._exit(3)


rl.init_audio_device = _open_audio_silent

_scf = rl.set_config_flags
_hide = (rl.FLAG_WINDOW_HIDDEN | rl.FLAG_WINDOW_ALWAYS_RUN | rl.FLAG_WINDOW_UNFOCUSED) if a.hidden else 0
rl.set_config_flags = lambda f: _scf((f & ~rl.FLAG_VSYNC_HINT) | _hide)
_stf = rl.set_target_fps
rl.set_target_fps = lambda n: _stf(0)

import settings as settings_mod  # noqa: E402
if (rw, rh) not in settings_mod.RESOLUTIONS:
    raise SystemExit(f"Resolution {(rw, rh)} not in settings.RESOLUTIONS: {settings_mod.RESOLUTIONS}")
res_idx = settings_mod.RESOLUTIONS.index((rw, rh))

_sinit = settings_mod.Settings.__init__
effective_settings = {}


def _settings(self, *x, **kw):
    _sinit(self, *x, **kw)
    self["resolution"] = res_idx
    self["fullscreen"] = False
    self["debug_chase"] = a.view == "chase"
    self["traffic"] = len(settings_mod.DENSITY) - 1
    self["peds"] = len(settings_mod.DENSITY) - 1
    if not a.own:
        self["detail"] = len(settings_mod.DETAIL) - 1
        self["character_detail"] = len(settings_mod.CHARACTER_DETAIL) - 1
        self["material_pack"] = len(settings_mod.MATERIAL_PACKS) - 1
        self["aa"] = a.aa
        self["scale"] = 1
        self["smog"] = True
        self["smog_level"] = 0.8
        self["pollution"] = 1.0
        self["car_gloss"] = True
        self["car_gloss_k"] = 1.0
        self["dof"] = bool(a.dof)
        self["dof_k"] = 1.0 if a.dof else 0.0
        self["dof_g"] = 0.4
    if not effective_settings:
        effective_settings.update({
            k: self[k] for k in (
                "resolution", "scale", "aa", "detail", "character_detail",
                "material_pack", "fullscreen", "smog", "car_gloss",
                "traffic", "peds", "dof", "dof_k", "time_speed",
            )
        })
        effective_settings["res_px"] = [rw, rh]


settings_mod.Settings.__init__ = _settings

import main as M  # noqa: E402
import raylib  # noqa: E402
from route_clock import CameraTrack, DispatchTrace, HZ, RouteClock, boulevard  # noqa: E402

if a.realtime:
    _fit = M.fit_window

    def _identity():
        from pathlib import Path
        from renderer_v2.upload import NATIVE_UPLOAD
        files = [Path(a.world) / "manifest.json", Path("assets/ultra.json"),
                 Path("src/_frame.json"), Path("src/renderer_v2/upload.py"),
                 Path("tools/perf_bench.py"), Path("tools/route_clock.py")]
        if a.trace_skyline:
            files.append(Path("tools/skyline_trace.py"))
        hashes = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in files if p.is_file()}
        if a.camera_track:
            hashes["camera_source"] = hashlib.sha256(Path(a.camera_track).read_bytes()).hexdigest()
        try:
            revision = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
            changes = subprocess.check_output(["git", "status", "--porcelain", "--untracked-files=no"])
        except (OSError, subprocess.CalledProcessError):
            revision, changes = None, None
        return dict(revision=revision, tracked_changes=bool(changes) if changes is not None else None,
                    files=hashes, seed=a.seed, segment_s=a.seg, settle_s=a.settle, native_upload=NATIVE_UPLOAD,
                    python=sys.version, adaptive=os.environ.get("SK242_PERF_ADAPTIVE") == "1")

    identity = _identity()

    def _fit_native(w, h):
        mon = rl.get_current_monitor()
        if w <= rl.get_monitor_width(mon) and h + 80 <= rl.get_monitor_height(mon):
            return w, h
        return _fit(w, h)

    M.fit_window = _fit_native


# ---- Windows process CPU time helper (for measuring traffic worker process CPU too) ----
def _proc_cpu_seconds(pid):
    if os.name != "nt" or not pid:
        return None
    try:
        k32 = ctypes.windll.kernel32
        h = k32.OpenProcess(0x0400, False, int(pid))  # PROCESS_QUERY_INFORMATION
        if not h:
            return None
        try:
            class FT(ctypes.Structure):
                _fields_ = [("lo", ctypes.c_uint32), ("hi", ctypes.c_uint32)]
            c, e, k, u = FT(), FT(), FT(), FT()
            if not k32.GetProcessTimes(h, ctypes.byref(c), ctypes.byref(e), ctypes.byref(k), ctypes.byref(u)):
                return None
            kt = (k.hi << 32) | k.lo
            ut = (u.hi << 32) | u.lo
            return (kt + ut) * 1e-7
        finally:
            k32.CloseHandle(h)
    except Exception:
        return None


def _mem_io(pid):
    """-> (working set MB, bytes read, read operations) of a process."""
    k32 = ctypes.windll.kernel32
    k32.OpenProcess.restype = ctypes.c_void_p
    h = ctypes.c_void_p(k32.OpenProcess(0x0400, False, int(pid)))
    pmc, io = (ctypes.c_size_t * 10)(), (ctypes.c_uint64 * 6)()
    ctypes.windll.psapi.GetProcessMemoryInfo(h, pmc, ctypes.sizeof(pmc))
    k32.GetProcessIoCounters(h, io)
    k32.CloseHandle(h)
    return pmc[2] / 1048576.0, io[3], io[0]


# ---- Background nvidia-smi GPU telemetry sampler ----
gpu_hw_samples = []
_hw_stop = threading.Event()
_hw_active = threading.Event()


def _hw_sampler():
    cmd = [
        "nvidia-smi",
        "--query-gpu=utilization.gpu,utilization.memory,memory.used,clocks.current.graphics,power.draw,temperature.gpu",
        "--format=csv,noheader,nounits",
    ]
    # Reuse a single sampler. Launching a process for each sample can
    # itself stall the display driver and distort the measured workload.
    while not _hw_active.wait(.25):
        if _hw_stop.is_set():
            return
    try:
        proc = subprocess.Popen([*cmd,"--loop-ms=250","--id=0"],text=True,stdout=subprocess.PIPE,
                                stderr=subprocess.DEVNULL,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
    except OSError:
        return
    try:
        for line in proc.stdout:
            if _hw_stop.is_set() or not _hw_active.is_set():
                break
            try:
                parts = [float(x.strip()) for x in line.split(",")]
                rss,read_bytes,read_ops = _mem_io(os.getpid())
                gpu_hw_samples.append({
                    "t": time.perf_counter(),
                    "gpu_util_pct": parts[0],
                    "mem_util_pct": parts[1],
                    "vram_mb": parts[2],
                    "gpu_clk_mhz": parts[3],
                    "power_w": parts[4],
                    "temp_c": parts[5],
                    "rss_mb": rss,
                    "workers_rss_mb": sum(_mem_io(p)[0] for p in state.get("wpids", ())),
                    "read_mb": read_bytes / 1048576.0,
                    "read_ops": read_ops,
                })
            except (OSError,ValueError,IndexError):
                continue
    finally:
        proc.terminate()
        proc.wait()
        proc.stdout.close()


if a.session:
    a.duration = 8 * (a.seg + a.settle)
    if a.routes:
        from scipy.interpolate import CubicSpline
        from vehicles import MAX_HELI_SPEED
        # Westbound carriageway from Novo Lisice via the Bato junction to Tri Biseri.
        # Parameterise by metres so slow frames cannot shorten the flight.
        path = [(4097,1927),(3912,1814),(3734,1704),(3583,1610),(3475,1529),
                (3310,1408),(3171,1302),(3026,1192),(2862,1068),(2739,971),
                (2676,930),(2636,912),(2593,899),(2565,893)]
        distances = [0.]
        for p,q in zip(path,path[1:]):
            distances.append(distances[-1]+math.dist(p,q))
        jane = CubicSpline(distances,path)
        flight_seconds = distances[-1]/MAX_HELI_SPEED
        a.duration = (0 if a.jane_flight else 6)*(a.seg+a.settle)+a.settle+flight_seconds

if a.camera_track:
    from types import SimpleNamespace
    from selfie import Selfie, VIEW

    with open(a.camera_track, encoding="utf-8") as file:
        source = json.load(file)
    if not source.get("realtime") or source.get("errors") or source["rt_size"] != [rw, rh]:
        ap.error("camera source needs matching resolution and a clean real-time run")
    track = CameraTrack(source)
    if set(track.tracks) != ({6} if a.jane_flight else set(range(7))):
        ap.error("missing or unexpected camera routes")
    for i, (ticks, _) in track.tracks.items():
        start = 0 if a.jane_flight else i * (a.seg + a.settle)
        end = start + a.settle + (flight_seconds if i == 6 else a.seg)
        if abs(ticks[0]/HZ-start) > .25 or abs(ticks[-1]/HZ-end) > .25:
            ap.error("camera schedule differs from the requested segments")
    del source
    _chase = Selfie.chase

    def _recorded_chase(self, sim, world, dt):
        if "seg" not in cur:
            return _chase(self, sim, world, dt)
        pose = track.at(cur["seg"], state["route_clock"].ticks)
        x,z = pose[-2:]
        sim.bench_eye = SimpleNamespace(x=x, y=z)
        cur["stream_focus"] = [x,z]
        self.cam = rl.Camera3D(rl.Vector3(*pose[:3]), rl.Vector3(*pose[3:6]),
                               rl.Vector3(*pose[6:9]), pose[9], rl.CAMERA_PERSPECTIVE)
        r = VIEW * 1.35 * (2 if cur["seg"] in (1,6) else 1)
        return self.cam, (x-r,z-r,x+r,z+r)

    Selfie.chase = _recorded_chase
_hw_thread = threading.Thread(target=_hw_sampler, daemon=True)
if not a.lean:
    _hw_thread.start()

# ---- Frame / Span / GPU / Draw Call state ----
frames, cur = [], {}
exclusive, span_path, scopes = {}, [], []
worker = {}
gpu = None
gpu_error = None
sim_ref = [None]
present_ref = [None]
renderer_ref = [None]

state = {
    "n": 0, "t": None, "ready": None,
    "measuring": False, "t_m0": None, "t_m1": None,
    "c0": None, "c1": None, "tm0": None, "tm1": None,
    "wc0": None, "wc1": None, "wpid": None,
    "f0": 0, "startup_s": 0.0, "warm_frames": 0, "warm_s": 0.0,
    "t_ready": None,
    "shots_done": set(),
    "rt_size": None, "win_size": None,
}

_orig_present_activate = M.present_mod.Present.activate


def _wrap_present_activate(self, w, h, *extra, **options):
    present_ref[0] = self
    res = _orig_present_activate(self, w, h, *extra, **options)
    if state["rt_size"] is None and self.rt is not None:
        state["rt_size"] = [self.rt.texture.width, self.rt.texture.height]
        state["win_size"] = [M.present_mod._orig_w(), M.present_mod._orig_h()]
    return res


M.present_mod.Present.activate = _wrap_present_activate


@contextmanager
def span(name):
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


calls = {"draw": 0, "instanced": 0}
for mod, names in (
    (rl, ("draw_model", "draw_mesh", "draw_model_ex", "draw_mesh_instanced")),
    (raylib, ("DrawModel", "DrawMesh", "DrawModelEx", "DrawMeshInstanced")),
):
    for nm in names:
        f0 = getattr(mod, nm)
        is_inst = "instanced" in nm.lower()

        def wrap(*x, _f=f0, _inst=is_inst):
            calls["draw"] += 1
            if _inst:
                calls["instanced"] += 1
            return _f(*x)

        if not a.lean:
            setattr(mod, nm, wrap)


def gpu_timeline():
    global gpu, gpu_error
    if a.gpu and state["measuring"]:
        if gpu is None and gpu_error is None:
            try:
                gpu = GpuTimeline()
            except RuntimeError as exc:
                gpu_error = str(exc)
        if gpu is not None and gpu.marks is None:
            gpu.collect()
            gpu.start()
        return gpu
    return None


# ---- Hook Sim.update to drive day-night cycle and record population ----
_sim_update = M.Sim.update


STOPS = (("Centar", 41.9961, 21.4316), ("Old Bazaar", 42.0007, 21.4375), ("Karposh", 42.0050, 21.3960), ("Avtokomanda", 42.0030, 21.4520))
SEGS = [(n, la, lo, h) for n, la, lo in STOPS for h in (13.0, 22.0)]


if a.routes:
    SEGS = [(label,0,0,13.) for label in ("Jane Sandanski", "Helicopter", "Square", "Star Aerodrom", "Market", "GTC", "Novo Lisice to Tri Biseri")]


def _route_step(sim, i, t):
    import actors
    import vehicles
    if state.get("seg") != i:
        state["seg"] = i
        print("[route]",SEGS[i][0],flush=True)
        if i == 0:
            c = sim.car
            c.set_health(100.)
            c.fuel = 1.
            c.x,c.y,c.h = sim.w.spawn
            c.vx,c.vy = 23*math.cos(c.h),23*math.sin(c.h)
            c.w = 0.
        elif i in (1,6):
            if sim.mode == "car":
                sim.car.player_car,sim.car.empty = False,True
            else:
                sim.walker,sim.mode = None,"car"
            c = sim.car = actors.Heli(-250.,945.,-.85,vehicles.HELI,0)
            sim.bodies.append(c)
            c.player_car,c.empty,c.name = True,False,actors.PLAYER_NAME
            c.fuel,c.rpm,c.az = 1.,1.,sim.w.ground_y(c.x,c.y)+155.
            c.vx,c.vy = vehicles.MAX_HELI_SPEED*math.cos(c.h),vehicles.MAX_HELI_SPEED*math.sin(c.h)
        else:
            if sim.mode == "car":
                sim.exit_car(force=True)
            wk = sim.walker
            wk.roof = None
            if i == 2:
                sim.teleport(266.,152.3)
                wk.x,wk.y,wk.h = 266.,152.3,0.
            elif i == 3:
                # Shopfront pavement by the boulevard, east along the footway.
                # The old coordinates resolved to 13 Noemvri, 1 km from Star Aerodrom.
                sim.teleport(2071.7,1049.1)
                wk.h = math.atan2(1040.7-1049.1,2098.4-2071.7)
            elif i==4:
                x,z,h,_,_ = max(sim.w.market_rows,key=lambda row:row[3])
                sim.teleport(x,z)
                wk.x,wk.y,wk.h = x,z,h
            else:
                with open("assets/buildings/osm_square_gtc_inside/manifest.json",encoding="utf8") as f:
                    lane = json.load(f)[0]["hall"]["lanes"][0]
                (x,z,y),(x1,z1,_) = lane[:2]
                sim.teleport(x,z)
                wk.x,wk.y,wk.az,wk.h = x,z,y,math.atan2(z1-z,x1-x)
    sim.clock.hour = 13.
    cur["seg"],cur["settle"] = i,t<a.settle
    if i == 6:
        s = min(distances[-1],max(0.,t-a.settle)*MAX_HELI_SPEED)
        c = sim.car
        c.x,c.y = map(float,jane(s))
        dx,dz = jane(s,1)
        c.h = math.atan2(dz,dx)
        c.vx,c.vy = MAX_HELI_SPEED*math.cos(c.h),MAX_HELI_SPEED*math.sin(c.h)
        c.vz,c.w = 0.,0.
        c.az = sim.w.ground_y(c.x,c.y)+76.-27.*s/distances[-1]
        cur["kmh"],cur["flight_m"] = c.speed*3.6,s
        if a.shots and t>=a.settle:
            for fraction,label in ((0.01,"novo_lisice"),(.32,"bato"),(.55,"jane"),(.78,"aerodrom"),(.92,"tri_biseri")):
                if s>=fraction*distances[-1]:
                    cur["route_shot"] = label
        return dict(throttle=1.,steer=0.)
    if a.shots and t<a.settle and t>=a.settle*.6:
        label = SEGS[i][0].lower().replace(" ","_")
        cur["route_shot"] = label+("_late" if t>=a.settle*.9 else "")
    if i<2:
        c = sim.car
        cur["kmh"] = c.speed*3.6
        if i==1:
            return dict(throttle=1.,steer=0.)
        if a.realtime:
            lane, margins, controls = boulevard(c, sim.w.spawn, sim.traffic.cars, state.get("lane"))
            state["lane"] = lane
            cur["drive"] = dict(controls, lane=lane, margins=margins, health=c.health, heading=c.h)
            return controls
        # Stay on the boulevard and steer around slower traffic ahead.
        x,z,h = sim.w.spawn
        dx,dz = math.cos(h),math.sin(h)
        side = (c.y-z)*dx-(c.x-x)*dz
        lanes = [0.,-3.25,-6.5]
        def clearance(lane):
            return min((along for car in sim.traffic.cars
                        if 0 < (along:=(car.x-c.x)*dx+(car.y-c.y)*dz) < 45
                        and abs((car.y-z)*dx-(car.x-x)*dz-lane)<2.),default=45.)
        # A stopped warm-up car may be boxed in at the spawn crossing.
        if not state.get("lane_start"):
            best,offset = max((clearance(l),l) for l in lanes)
            c.x,c.y = x-dz*offset,z+dx*offset
            state["lane_start"] = True
            side = offset
        free,lane = max((clearance(l)-.5*abs(side-l),l) for l in lanes)
        steer = (lane-side)*.08-1.6*math.sin(c.h-h)
        return dict(throttle=1. if free>8. else 0.,steer=max(-1.,min(1.,steer)))
    cur["walk_x"],cur["walk_z"] = sim.walker.x,sim.walker.y
    cur["inside"] = bool(sim.walker.indoor or getattr(sim.walker,"roof",None))
    return dict(move=(0. if t<4 else .18,1.),run=False)


import cpusched  # noqa: E402 - src is on the path by now


def _session_step(self, inp, elapsed=None):
    """Where the scripted session is now: jump to the next district, hold its hour, walk / fire."""
    from geo import project
    t = time.perf_counter() - state["t_m0"] if elapsed is None else elapsed
    for i, (_n, _la, _lo, _h) in enumerate(SEGS):
        if a.jane_flight and i<6:
            continue
        d = (flight_seconds if a.routes and i==6 else a.seg) + a.settle
        if t < d or i == len(SEGS)-1:
            break
        t -= d
    if a.routes:
        return dict(dict(inp,handbrake=False,horn=False,run=False),**_route_step(self,i,t))
    name, la, lo, hour = SEGS[i]
    if state.get("seg") != i:
        if state.get("seg") is None or SEGS[state["seg"]][0] != name:
            self.teleport(*project(la, lo))
        state["seg"] = i
    self.clock.hour = hour
    cur["seg"], cur["settle"] = i, t < a.settle
    if t < a.settle:                                  # how fast the main core runs right now: a laptop swings by 30% between runs
        c0, x = time.perf_counter(), 0
        for k in range(20000):
            x += k * k
        cur["calib"] = (time.perf_counter() - c0) * 1000.0
        cur["cpu"] = cpusched.cpu_now()
    wk = self.walker
    if self.mode == "foot" and wk is not None:
        wk.health = 100
        wk.weapon, wk.ammo = "kalash", 99
        inp = dict(inp, attack=(t % 3.0) < 1.5)
    elif self.mode == "car":
        self.car.set_health(100.0)
    return inp


def _bench_sim_update(self, dt, inp, steps):
    sim_ref[0] = self
    cur["pmode"], cur["hour"] = self.mode, self.clock.hour
    if a.realtime and state["measuring"]:
        clock = state["route_clock"]

        def tick(t):
            controls = _session_step(self, inp, t)
            _sim_update(self, 1 / HZ, controls, steps)

        timing = clock.advance(time.perf_counter(), tick)
        if not timing["steps"]:
            cur.update(state.get("last_route", {"settle": True}))
        else:
            state["last_route"] = {k: cur[k] for k in ("seg", "settle", "kmh", "flight_m",
                                                       "walk_x", "walk_z", "inside") if k in cur}
        cur["clock"] = clock.sample(timing, self.sim_t)
        actor = self.walker if self.mode == "foot" else self.car
        cur["xy"] = [actor.x, actor.y]
        cur["density"] = [self.dens_traffic, self.dens_peds]
    elif a.routes and not state["measuring"]:
        inp = dict(inp,handbrake=True,throttle=0.,steer=0.,horn=False)
    elif state["measuring"] and a.session:
        inp = _session_step(self, inp)
    elif state["measuring"]:
        elapsed = time.perf_counter() - state["t_m0"]
        progress = min(1.0, elapsed / max(0.01, a.duration))
        # Sweep full 24h: 12:00 (noon) -> 18:00 (dusk) -> 00:00 (night) -> 06:00 (dawn) -> 12:00
        self.clock.hour = (12.0 + 24.0 * progress) % 24.0
    elif state["ready"] is not None:
        # Hold peak rush hour during warm-up so traffic & peds densify maximally
        self.clock.hour = 17.5
    res = None if a.realtime and state["measuring"] else _sim_update(self, dt, inp, steps)
    cur["hour"] = round(self.clock.hour, 3)
    cur["dark"] = round(self.clock.dark, 3)
    cur["cars"] = len(self.traffic.cars)
    cur["car_target"] = self.traffic.target
    cur["peds"] = len(self.peds.list)
    cur["ped_target"] = self.peds.target
    cur["bodies"] = len(self.bodies)
    cur["pmode"] = self.mode
    return res


M.Sim.update = _bench_sim_update

if a.trace_workers:
    import trafficproc
    _tp_step = trafficproc.TrafficProc.step
    trace = DispatchTrace()

    def _trace_dispatch(tp, dt, *args):
        result, event = trace.step(tp, dt, tp.sim.sim_t, _tp_step, *args)
        cur.setdefault("traffic_steps", []).append(event)
        return result

    trafficproc.TrafficProc.step = _trace_dispatch

# ---- Hook Guard.run & subsystem methods ----
orig_run = M.Guard.run
orig_guard_init = M.Guard.__init__
errors = {}


def guard_init(self, *args, **kw):
    global errors
    orig_guard_init(self, *args, **kw)
    # Guard.part catches nested failures itself. Observing only Guard.run
    # misses disabled render passes and silently invalidates timing runs.
    errors = self.errors


M.Guard.__init__ = guard_init


def run(self, nm, fn, *x, **kw):
    t0 = time.perf_counter()
    c0 = calls["draw"]
    try:
        if a.gpu and nm in ("stream", "farprep", "sun", "nightprep", "night", "particles", "smog", "hud"):
            tl = gpu_timeline()
            if tl is not None:
                tl.mark("pre_" + nm)
        with span(nm):
            result = orig_run(self, nm, fn, *x, **kw)
        if gpu is not None and nm in ("stream", "farprep", "sun", "nightprep", "render", "night", "particles", "smog", "hud"):
            gpu.mark("scene" if nm == "render" else nm)
        return result
    finally:
        cur[nm] = cur.get(nm, 0.0) + (time.perf_counter() - t0) * 1000
        if calls["draw"] != c0:
            cur["calls_" + nm] = cur.get("calls_" + nm, 0) + calls["draw"] - c0


if not a.lean:
    M.Guard.run = run
    orig_part = M.Guard.part

    def part(self, name, fn, *args, **kw):
        # The renderer uses Guard.part directly for vegetation, markets, litter etc.
        # Guard.run already records its own top-level span.
        if not span_path or span_path[-1] == name:
            return orig_part(self, name, fn, *args, **kw)
        with span(name):
            return orig_part(self, name, fn, *args, **kw)

    M.Guard.part = part

    from render import Renderer
    _shadow_actors = Renderer.shadow_actors

    def shadow_actors(*args, **kw):
        # Time iteration, not creation of the generator.
        with span("render.shadow_actors"):
            yield from _shadow_actors(*args, **kw)

    Renderer.shadow_actors = shadow_actors


# Measure individual uploads, since the renderer checks its budget between models.
import gl3d
_make_model = gl3d.make_model


def _timed_model(*args, **kwargs):
    if not state["measuring"]:
        return _make_model(*args, **kwargs)
    start = time.perf_counter()
    try:
        with span("model_upload"):
            return _make_model(*args, **kwargs)
    finally:
        cur.setdefault("model_upload_ms", []).append((time.perf_counter() - start) * 1000)


if not a.lean:
    gl3d.make_model = _timed_model


def _sub(modname, cls, meth):
    try:
        C = getattr(__import__(modname,fromlist=[cls]), cls)
        f0 = getattr(C, meth)
    except (ImportError, AttributeError):
        return
    tagn = f"{modname}.{cls}.{meth}" if meth == "update" else f"{modname}.{meth}"

    def w(*x, **kw):
        if modname == "render" and cls == "Renderer" and renderer_ref[0] is None:
            renderer_ref[0] = x[0]
        t0, c0 = time.perf_counter(), calls["draw"]
        try:
            if gpu is not None and modname == "present" and meth == "end":
                gpu.mark("ui_before_composite")
            probe = gpu is not None and cls == "Reflections"
            if probe:
                gpu.mark("pre_reflection_" + meth)
            with span(tagn):
                result = f0(*x, **kw)
            if probe:
                gpu.mark("reflection_" + meth)
            if modname == "trafficproc" and x[0].ok:
                worker.update(compute_ms=x[0].ms, wait_ms=x[0].wait_ms)
                if state["wpid"] is None and getattr(x[0], "proc", None) is not None:
                    state["wpid"] = x[0].proc.pid
            return result
        finally:
            cur[tagn] = cur.get(tagn, 0.0) + (time.perf_counter() - t0) * 1000
            if calls["draw"] != c0:
                cur["calls_" + tagn] = cur.get("calls_" + tagn, 0) + calls["draw"] - c0

    setattr(C, meth, w)


for module, cls, methods in (
    ("render", "Renderer", "_actors _decals _overview _collect_models _visible_meshes _shadow_batch _proj_shadow _shots _balls _draw_vehicle_models _draw_ped_models prepare_far draw"),
    ("render", "Batch", "flush"),
    ("farview", "FarView", "prepare draw windows"),
    ("present", "Present", "activate begin ui_layer end"),
    ("renderer_v2.reflections", "Reflections", "prepare capture"),
    ("renderer_v2.skyline_meshes", "SkylineMeshes", "draw_all"),
    ("renderer_v2.shadows", "ActorRanges", "prepare"),
    ("renderer_v2.shadows", "Atlas", "actors headlights local"),
    ("selfie", "Selfie", "sky haze overlay chase"),
    ("poi", "Pois", "draw"),
    ("fx", "Particles", "draw update"),
    ("bake", "Streamer", "update _load_meshes _bake _evict _flush_decals"),
    ("night", "Night", "prepare draw _beam _glow _seen _lights"),
    ("lightmap", "LightMap", "render overlay windows _update_overlay"),
    ("sunshadow", "SunShadow", "update _draw_depth _step_job"),
    ("actors", "Traffic", "update"),
    ("actors", "Peds", "update"),
    ("npclife", "NpcLife", "update"),
    ("actors", "Sim", "_dispatch _parked _traffic_crashes _swing_tick"),
    ("actors", "Walker", "update"),
    ("trafficproc", "TrafficProc", "step"),
    ("clock", "GameClock", "update"),
    ("stations", "Stations", "update"),
    ("services", "Services", "update"),
    ("chaos", "Chaos", "update"),
    ("transit", "Transit", "update"),
    ("compounds", "Compounds", "update"),
    ("kids", "Kids", "update"),
    ("dogs", "Dogs", "update"),
    ("birds", "Birds", "update"),
    ("rentals", "Rentals", "update"),
    ("works", "Works", "update"),
    ("projectiles", "Projectiles", "update"),
    ("trains", "Trains", "update draw"),
    ("signals", "Signals", "update draw"),
    ("audio", "Audio", "update"),
    ("hud", "Hud", "draw"),
):
    for method in methods.split():
        if not a.lean:
            _sub(module, cls, method)

if a.lean and (a.shots or a.realtime):
    from render import Renderer
    _original_draw = Renderer.draw

    def remember_view(self,*args,**kw):
        renderer_ref[0] = self
        return _original_draw(self,*args,**kw)

    Renderer.draw = remember_view

if a.realtime:
    from render import Renderer
    _actor_pass = Renderer._actors

    def completed_actors(view, *args, **kwargs):
        result = _actor_pass(view, *args, **kwargs)
        if not view._mirror:
            cur["main_actor_passes"] = cur.get("main_actor_passes", 0) + 1
        return result

    Renderer._actors = completed_actors

if a.trace_skyline:
    from skyline_trace import SkylineTrace
    skyline_trace = SkylineTrace(lambda: renderer_ref[0], lambda: cur, a.preload_skyline)
    skyline_trace.install()

if a.flight_qa:
    import flight_qa
    from renderer_v2.skyline_meshes import SkylineMeshes
    _draw_sky = SkylineMeshes.draw_all

    def compare_flight(scene,fr,depth=None):
        label = cur.get("route_shot")
        if not label or label in state["shots_done"] or renderer_ref[0]._mirror:
            return _draw_sky(scene,fr,depth)
        start = time.perf_counter()
        flight_qa.compare(scene,fr,depth,_draw_sky,a.shots+"_"+label)
        state["t_m0"] += time.perf_counter()-start

    SkylineMeshes.draw_all = compare_flight

import gc  # noqa: E402
_gc_t = [0.0]


def _gccb(phase, info):
    if phase == "start":
        _gc_t[0] = time.perf_counter()
    else:
        k = f"gc{info['generation']}"
        cur[k] = cur.get(k, 0.0) + (time.perf_counter() - _gc_t[0]) * 1000


gc.callbacks.append(_gccb)

prof = cProfile.Profile() if a.prof else None
_log0 = M.log


def _log(msg):
    if "[game] ready" in str(msg) and state["ready"] is None:
        state["ready"] = state["n"]
        state["t_ready"] = time.perf_counter()
        state["startup_s"] = state["t_ready"] - t_start
    return _log0(msg)


M.log = _log

_bd = rl.begin_drawing
_close = rl.close_window
_ed = rl.end_drawing


def begin_drawing():
    tl = gpu_timeline()
    if tl is not None:
        tl.mark("before_scene")
    return _bd()


def close_window():
    if gpu is not None:
        gpu.collect(wait=True)
    if prof:
        prof.disable()
    return _close()


_screens = []

def _maybe_shot():
    if not a.shots or not state["measuring"]:
        return
    h = cur.get("hour", 12.0)
    targets = (("day", 13.0), ("dusk", 19.0), ("night", 23.5))
    if a.routes:
        targets = [(cur["route_shot"],h)] if "route_shot" in cur else []
    for label, th in targets:
        if label not in state["shots_done"] and abs(h - th) < 0.45:
            state["shots_done"].add(label)
            try:
                img = rl.load_image_from_screen()
                outp = f"{a.shots}_{label}.png"
                _screens.append((img,outp))
                if "flight_m" in cur and renderer_ref[0]:
                    view = renderer_ref[0]
                    cam = view._cam
                    xyz = lambda v:[v.x,v.y,v.z]
                    with open(outp[:-4]+".json","w") as f:
                        json.dump(dict(position=xyz(cam.position),target=xyz(cam.target),up=xyz(cam.up),
                                       fovy=cam.fovy,clip=list(view._clip),metres=cur["flight_m"],
                                       near=list(view.st.meshes),fine=view.farview.skyline.queue,
                                       exterior=bool(view.farview.skyline.exteriors)),f)
            except Exception as exc:
                print("[bench] capture failed",exc)


def end_drawing():
    global cur
    _maybe_shot()
    t0 = time.perf_counter()
    if gpu is not None:
        gpu.finish(cur)
    with span("swap"):
        r = _ed()
    t1 = time.perf_counter()
    cur["swap"] = (t1 - t0) * 1000
    if renderer_ref[0] is not None:
        if a.realtime and state["measuring"]:
            cam = renderer_ref[0]._cam
            cur["camera"] = [cam.position.x, cam.position.y, cam.position.z,
                             cam.target.x, cam.target.y, cam.target.z,
                             cam.up.x, cam.up.y, cam.up.z, cam.fovy]
        cur["drawn_chunks"] = renderer_ref[0].drawn_chunks
        cur["drawn_meshes"] = renderer_ref[0].drawn_meshes
        if a.routes and state["measuring"]:
            st = renderer_ref[0].st
            if st.focus:
                x,z = st.focus
                size = st.world.chunk
                cell = math.floor(x/size),math.floor(z/size)
                if state.get("cell") != cell:
                    state["cell"] = cell
                    fronts = getattr(getattr(st.world,"_ultra",None),"fronts",{})
                    state["nearby"] = [(k,b) for k,boxes in fronts.items() for b in boxes
                                       if b[0]//size<=cell[0]<=b[2]//size and b[1]//size<=cell[1]<=b[3]//size]
                here = {k for k,(x0,z0,x1,z1) in state["nearby"] if x0<=x<=x1 and z0<=z<=z1}
                cur["owners_at_player"] = len(here)
                cur["pending_at_player"] = sum(k not in st.meshes for k in here)
            skyline = renderer_ref[0].farview.skyline
            if skyline:
                cur["skyline_selected"] = len(skyline.selected)
                cur["skyline_resident"] = sum(k in skyline.ready for k in skyline.selected)
                cur["skyline_near"] = sum(k in renderer_ref[0].st.meshes for k in skyline.selected)
                cur["skyline_ordinary"] = sum(k not in skyline.ultra for k in skyline.queue)
                cur["skyline_drawn"] = len(skyline.queue)
                cur["skyline_faces"] = skyline.visible_faces() if skyline.gpu else 0
    scene = gl3d.geometry.ACTIVE
    if scene is not None and a.routes:
        cur["meshlet_draws"] = scene.submissions - state.get("meshlet_draws",0)
        state["meshlet_draws"] = scene.submissions
        cur["meshlet_resident"] = len(scene.live)
        cur["meshlet_built"] = scene.uploaded
        if not a.lean:
            for field in ("commands", "batches"):
                total = getattr(scene, field)
                cur["native_"+field] = total - state.get(field, 0)
                state[field] = total
        cur["meshlet_bytes"] = scene.resident_bytes
        cur["meshlet_hits"] = scene.cache.hits
        cur["meshlet_misses"] = scene.cache.misses
    if state["t"] is not None:
        cur["frame"] = (t1 - state["t"]) * 1000
        cur["calls"] = calls["draw"]
        cur["instanced_calls"] = calls["instanced"]
        cur["exclusive_ms"] = {k: round(v / 1e6, 4) for k, v in exclusive.items()}
        cur["worker_ms"] = dict(worker)
        if state["measuring"]:
            if a.realtime:
                cur["focused"] = rl.is_window_focused()
                cur["present_s"] = t1
                cur["frame_id"] = len(frames)
            cur["t_rel"] = round(t1 - state["t_m0"], 4)
            cur["cpu_main"] = (time.thread_time() - state.get("tt", 0.0)) * 1000 if "tt" in state else 0.0
            frames.append(cur)
    state["t"], state["tt"] = t1, time.thread_time()
    cur = {}
    exclusive.clear()
    worker.clear()
    calls["draw"] = 0
    calls["instanced"] = 0
    state["n"] += 1

    # Transition from warmup -> measured day-night cycle once traffic densifies
    if state["ready"] is not None and not state["measuring"]:
        wf = state["n"] - state["ready"]
        sim = sim_ref[0]
        dense = False
        if sim is not None and wf >= a.warm:
            cars = len(sim.traffic.cars)
            ctgt = max(1, sim.traffic.target)
            peds = len(sim.peds.list)
            ptgt = max(1, sim.peds.target)
            if (cars >= 0.80 * ctgt and peds >= 0.70 * ptgt) or wf >= a.warm_max:
                dense = True
        if dense:
            state["measuring"] = True
            state["warm_frames"] = wf
            state["warm_population"] = [cars, ctgt, peds, ptgt]
            state["warm_s"] = t1 - state["t_ready"]
            state["t_m0"] = t1
            if a.realtime:
                state["route_clock"] = RouteClock(t1, sim.sim_t)
                state["refresh"] = rl.get_monitor_refresh_rate(rl.get_current_monitor())
            state["c0"] = time.process_time()
            state["tm0"] = time.thread_time()
            if sim is not None and getattr(sim, "tproc", None) is not None:
                ws = getattr(sim.tproc, "ws", None) or getattr(sim.tproc, "workers", None) or []
                state["wpids"] = [w.proc.pid for w in ws if getattr(w, "proc", None) is not None and w.proc.pid]
            state["wc0"] = sum(v for v in (_proc_cpu_seconds(p) for p in state.get("wpids", ())) if v is not None) if state.get("wpids") else None
            _hw_active.set()
            if prof:
                prof.enable()
            print(f"[bench] output volume {rl.get_master_volume():.2f}")
            print(f"[bench] warmup done ({wf} frames, {state['warm_s']:.1f}s) -> cars={len(sim.traffic.cars)}/{sim.traffic.target}, "
                  f"peds={len(sim.peds.list)}/{sim.peds.target}; starting {a.duration:.1f}s 24h cycle...", flush=True)
    elif state["measuring"]:
        state["t_m1"] = t1
        state["c1"] = time.process_time()
        state["tm1"] = time.thread_time()
        # The clock can cross the finish during a long frame. Sample the endpoint too.
        if t1 - state["t_m0"] >= a.duration and (not a.routes or frames[-1].get("flight_m",0.) >= distances[-1]):
            state["wc1"] = sum(v for v in (_proc_cpu_seconds(p) for p in state.get("wpids", ())) if v is not None) if state.get("wpids") else None
            _hw_active.clear()
            if gpu is not None:
                gpu.collect(wait=True)
            if prof:
                prof.disable()
            raise SystemExit(0)
    return r


rl.begin_drawing = begin_drawing
rl.close_window = close_window
rl.end_drawing = end_drawing


def _no_hard_exit(code=0):
    raise SystemExit(code)


os._exit = _no_hard_exit

# As in perf.py, scripted drives do not generate human input. Limit this
# power request to the capture, restoring the calling thread's prior state.
previous_power = 0
if sys.platform == "win32":
    import ctypes
    execution_state = ctypes.windll.kernel32.SetThreadExecutionState
    execution_state.argtypes = [ctypes.c_uint]
    execution_state.restype = ctypes.c_uint
    previous_power = execution_state(0x80000003)
t_start = time.perf_counter()
exit_code = 0
try:
    M.main()
except SystemExit as exc:
    exit_code = exc.code or 0
finally:
    if previous_power:
        execution_state(previous_power)
    _hw_stop.set()
    if _hw_thread.is_alive():
        _hw_thread.join(timeout=2.)
    # The measured window exits from end_drawing before main's shutdown.
    import modelpool
    modelpool.stop()
    if getattr(sim_ref[0], "tproc", None) is not None:
        sim_ref[0].tproc.stop()
    if prof:
        prof.disable()

# Save the exact readbacks only once the measured route has finished. PNG
# compression during settling used up hundreds of milliseconds of streaming.
for img,outp in _screens:
    try:
        os.makedirs(os.path.dirname(os.path.abspath(outp)), exist_ok=True)
        if not rl.export_image(img, outp):
            print("[bench] export failed",outp)
    finally:
        rl.unload_image(img)

if not frames:
    raise SystemExit(f"[bench] no measured frames (exit={exit_code})")

transitions = []
if a.session:
    if a.realtime:
        transitions = [f for f in frames if f.get("settle", True)]
    _cal = sorted(f["calib"] for f in frames if "calib" in f)
    state["calib"] = round(_cal[len(_cal) // 2], 3) if _cal else None
    state["calib_by_stop"] = []                       # [speed reference, {logical CPU: frames}] for each of the 8 stops
    for i in range(len(SEGS)):
        fs = [f for f in frames if f.get("seg") == i and "calib" in f]
        c = sorted(f["calib"] for f in fs)
        state["calib_by_stop"].append([round(c[len(c) // 2], 3) if c else None, {k: sum(f["cpu"] == k for f in fs) for k in {f["cpu"] for f in fs}}])
    frames = [f for f in frames if not f.get("settle", True)]
    state["modes"] = sorted({f["pmode"] for f in frames})
ft = [f["frame"] for f in frames]
q = sorted(ft)
n = len(ft)
wall = (state["t_m1"] - state["t_m0"]) if (state["t_m1"] and state["t_m0"]) else sum(ft) / 1000.0
cpu_proc = (state["c1"] - state["c0"]) if (state["c1"] is not None and state["c0"] is not None) else 0.0
cpu_main = (state["tm1"] - state["tm0"]) if (state["tm1"] is not None and state["tm0"] is not None) else 0.0
cpu_worker = (state["wc1"] - state["wc0"]) if (state["wc1"] is not None and state["wc0"] is not None) else None

# Aggregate exclusive spans
all_spans = sorted({k for f in frames for k in f.get("exclusive_ms", {})})
excl_mean = {k: round(sum(f["exclusive_ms"].get(k, 0.0) for f in frames) / n, 3) for k in all_spans}
excl_p95 = {}
for k in all_spans:
    vals = sorted(f["exclusive_ms"].get(k, 0.0) for f in frames)
    excl_p95[k] = round(vals[min(n - 1, int(n * 0.95))], 3)

# Aggregate inclusive keys
inc_keys = sorted({k for f in frames for k in f if isinstance(f[k], (int, float)) and k not in ("frame", "t_rel", "hour", "dark")})
inc_mean = {k: round(sum(f.get(k, 0.0) for f in frames) / n, 3) for k in inc_keys}

# Day / Dusk / Night phase split
def _phase(h):
    if 8.0 <= h < 17.5:
        return "day"
    if (5.5 <= h < 8.0) or (17.5 <= h < 20.5):
        return "twilight"
    return "night"


phases = {}
for ph in ("day", "twilight", "night"):
    pf = [f for f in frames if _phase(f.get("hour", 12.0)) == ph]
    if pf:
        pft = sorted(f["frame"] for f in pf)
        pn = len(pft)
        phases[ph] = {
            "frames": pn,
            "mean_ms": round(statistics.mean(pft), 2),
            "median_ms": round(statistics.median(pft), 2),
            "p95_ms": round(pft[min(pn - 1, int(pn * 0.95))], 2),
            "p99_ms": round(pft[min(pn - 1, int(pn * 0.99))], 2),
            "fps": round(1000.0 / statistics.mean(pft), 1),
            "pct_under_16_7": round(100.0 * sum(1 for x in pft if x <= 16.67) / pn, 1),
            "mean_calls": round(statistics.mean(f.get("calls", 0) for f in pf), 1),
            "mean_cars": round(statistics.mean(f.get("cars", 0) for f in pf), 1),
            "mean_peds": round(statistics.mean(f.get("peds", 0) for f in pf), 1),
        }

segments = []
for i_ in sorted({f["seg"] for f in frames}) if a.session else ():
    sf = [f for f in frames if f["seg"] == i_]
    sft = sorted(f["frame"] for f in sf)
    segments.append({"stop": SEGS[i_][0], "hour": SEGS[i_][3], "frames": len(sf), "fps": round(1000.0 / statistics.mean(sft), 1),
                     "median_ms": round(statistics.median(sft), 2), "p95_ms": round(sft[min(len(sft) - 1, int(len(sft) * 0.95))], 2),
                     "p99_ms": round(sft[int(len(sft)*.99)],2),
                     "pct_120": round(100*sum(ms<=1000/120 for ms in sft)/len(sft),2),
                     "kmh": round(statistics.mean(f.get("kmh",0) for f in sf),1),
                     "flight_m": round(max(f.get("flight_m",0) for f in sf),1),
                     "inside_frames": sum(f.get("inside",False) for f in sf),
                     "worst_ms": round(sft[-1], 1), "pct_under_16_7": round(100.0 * sum(1 for x in sft if x <= 16.67) / len(sft), 1),
                     "cpu_main_ms": round(statistics.mean(f["cpu_main"] for f in sf), 2),
                     "cars": max(f.get("cars", 0) for f in sf), "peds": max(f.get("peds", 0) for f in sf), "calls": round(statistics.mean(f["calls"] for f in sf))})

# GPU timestamp summary
gpu_frames = [f["gpu_ms"] for f in frames if "gpu_ms" in f]
gpu_summary = {}
if gpu_frames:
    gkeys = sorted({k for g in gpu_frames for k in g})
    gpu_summary = {
        "covered_frames": len(gpu_frames),
        "total_frames": n,
        "passes_mean_ms": {k: round(sum(g.get(k, 0.0) for g in gpu_frames) / len(gpu_frames), 3) for k in gkeys},
        "total_mean_ms": round(sum(sum(g.values()) for g in gpu_frames) / len(gpu_frames), 3),
        "passes_by_phase": {},
    }
    for ph in ("day", "twilight", "night"):
        pg = [f["gpu_ms"] for f in frames if "gpu_ms" in f and _phase(f.get("hour", 12.0)) == ph]
        if pg:
            gpu_summary["passes_by_phase"][ph] = {
                k: round(sum(g.get(k, 0.0) for g in pg) / len(pg), 3) for k in gkeys
            }

# Hardware nvidia-smi summary
hw_summary = {}
if gpu_hw_samples:
    for k in ("gpu_util_pct", "mem_util_pct", "vram_mb", "gpu_clk_mhz", "power_w", "temp_c", "rss_mb", "workers_rss_mb", "read_mb", "read_ops"):
        vals = [s[k] for s in gpu_hw_samples]
        hw_summary[k] = {
            "mean": round(statistics.mean(vals), 1),
            "max": round(max(vals), 1),
            "min": round(min(vals), 1),
        }

one_pct_count = max(1, n // 100)
one_pct_low_ms = statistics.mean(q[-one_pct_count:])

out = {
    "tag": a.tag,
    "identity": identity if a.realtime else None,
    "realtime": a.realtime,
    "camera_track": a.camera_track,
    "trace_workers": a.trace_workers,
    "refresh_hz": state.get("refresh"),
    "hidden": a.hidden,
    "muted": a.mute,
    "shots": bool(a.shots),
    "transitions": transitions,
    "flight_qa": a.flight_qa,
    "lean": a.lean,
    "view": a.view,
    "mode": a.mode,
    "res_req": [rw, rh],
    "rt_size": state["rt_size"],
    "win_size": state["win_size"],
    "renderer": gpu_choice.active,
    "settings": effective_settings,
    "startup_s": round(state["startup_s"], 2),
    "warm_frames": state["warm_frames"],
    "warm_population": state.get("warm_population"),
    "warm_s": round(state["warm_s"], 2),
    "wall_s": round(wall, 3),
    "frames": n,
    "model_uploads": {
        "count": sum(len(f.get("model_upload_ms", ())) for f in frames),
        "worst_ms": round(max((v for f in frames for v in f.get("model_upload_ms", ())), default=0), 3),
    },
    "frame_ms": {
        "over_50": sum(v > 50 for v in ft),
        "over_100": sum(v > 100 for v in ft),
        "mean": round(statistics.mean(ft), 2),
        "median": round(statistics.median(ft), 2),
        "p90": round(q[min(n - 1, int(n * 0.90))], 2),
        "p95": round(q[min(n - 1, int(n * 0.95))], 2),
        "p99": round(q[min(n - 1, int(n * 0.99))], 2),
        "one_pct_low_ms": round(one_pct_low_ms, 2),
        "worst": round(q[-1], 2),
        "pct_under_16_7": round(100.0 * sum(1 for x in ft if x <= 16.67) / n, 1),
    },
    "fps": {
        "mean": round(1000.0 / statistics.mean(ft), 1),
        "median": round(1000.0 / statistics.median(ft), 1),
        "p95": round(1000.0 / q[min(n - 1, int(n * 0.95))], 1),
        "one_pct_low": round(1000.0 / one_pct_low_ms, 1),
    },
    "cpu": {
        "main_thread_ms_per_frame": round(statistics.mean(f.get("cpu_main", 0.0) for f in frames), 2),
        "main_thread_util_pct": round(100.0 * cpu_main / max(0.001, wall), 1),
        "process_cores_busy": round(cpu_proc / max(0.001, wall), 2),
        "worker_cores_busy": round(cpu_worker / max(0.001, wall), 2) if cpu_worker is not None else None,
        "total_cores_busy": round((cpu_proc + (cpu_worker or 0.0)) / max(0.001, wall), 2),
        "cpu_count": os.cpu_count(),
    },
    "population": {
        "cars": [min(f.get("cars", 0) for f in frames), max(f.get("cars", 0) for f in frames)],
        "car_target": [min(f.get("car_target", 0) for f in frames), max(f.get("car_target", 0) for f in frames)],
        "peds": [min(f.get("peds", 0) for f in frames), max(f.get("peds", 0) for f in frames)],
        "ped_target": [min(f.get("ped_target", 0) for f in frames), max(f.get("ped_target", 0) for f in frames)],
        "bodies": [min(f.get("bodies", 0) for f in frames), max(f.get("bodies", 0) for f in frames)],
    },
    "phases": phases,
    "segments": segments,
    "modes": state.get("modes"),
    "calib_ms": state.get("calib"),
    "calib_by_stop": state.get("calib_by_stop"),
    "exclusive_mean_ms": excl_mean,
    "exclusive_p95_ms": excl_p95,
    "inclusive_mean": inc_mean,
    "gpu_timeline": gpu_summary,
    "gpu_error": gpu_error,
    "gpu_hw": hw_summary,
    "gpu_hw_samples": gpu_hw_samples,
    "errors": errors,
    "samples": frames,
}

if prof:
    os.makedirs(os.path.join(ROOT, "logs"), exist_ok=True)
    prof.dump_stats(os.path.join(ROOT, "logs", f"bench_{a.tag}.prof"))
    st = pstats.Stats(prof)
    rows_tot = sorted(st.stats.items(), key=lambda kv: -kv[1][2])[:50]
    rows_cum = sorted(st.stats.items(), key=lambda kv: -kv[1][3])[:50]
    out["top_tottime"] = [
        [f"{os.path.basename(k[0])}:{k[1]} {k[2]}", v[1], round(v[2] * 1000 / n, 3), round(v[3] * 1000 / n, 3)]
        for k, v in rows_tot
    ]
    out["top_cumtime"] = [
        [f"{os.path.basename(k[0])}:{k[1]} {k[2]}", v[1], round(v[2] * 1000 / n, 3), round(v[3] * 1000 / n, 3)]
        for k, v in rows_cum
    ]

os.makedirs(os.path.join(ROOT, "logs"), exist_ok=True)
out_path = os.path.join(ROOT, "logs", f"bench_{a.tag}.json")
if a.trace_skyline:
    out["skyline_trace"] = skyline_trace.data
with open(out_path, "w", encoding="utf-8") as f:
    json.dump(out, f, indent=1, ensure_ascii=False)

print(f"\n=== BENCHMARK {a.tag} ({rw}x{rh}, rt={state['rt_size']}, view={a.view}) ===")
print(f"Wall: {wall:.2f}s | Frames: {n} | Mean FPS: {out['fps']['mean']} | Median FPS: {out['fps']['median']} | 1% Low FPS: {out['fps']['one_pct_low']}")
print(f"Frame ms: mean={out['frame_ms']['mean']} median={out['frame_ms']['median']} p95={out['frame_ms']['p95']} p99={out['frame_ms']['p99']} worst={out['frame_ms']['worst']} | <=16.67ms: {out['frame_ms']['pct_under_16_7']}%" + (f" | speed reference {out['calib_ms']} ms" if out.get("calib_ms") else ""))
print(f"CPU: main_thread={out['cpu']['main_thread_ms_per_frame']}ms/f ({out['cpu']['main_thread_util_pct']}%) | proc={out['cpu']['process_cores_busy']} cores | worker={out['cpu']['worker_cores_busy']} cores")
if hw_summary:
    print(f"GPU HW: util={hw_summary['gpu_util_pct']['mean']}% (max {hw_summary['gpu_util_pct']['max']}%) | mem={hw_summary['mem_util_pct']['mean']}% | VRAM={hw_summary['vram_mb']['mean']}MB | clk={hw_summary['gpu_clk_mhz']['mean']}MHz | pwr={hw_summary['power_w']['mean']}W")
print(f"Pop: cars={out['population']['cars']} peds={out['population']['peds']} bodies={out['population']['bodies']} | draw_calls/f={inc_mean.get('calls', 0)} (instanced={inc_mean.get('instanced_calls', 0)})")
print("Phases:", {k: f"{v['mean_ms']}ms ({v['fps']}fps, {v['pct_under_16_7']}%<=16.7ms)" for k, v in phases.items()})
for s_ in segments:
    print("  ", s_)
print("Top exclusive CPU spans (ms/frame):")
for k, v in sorted(excl_mean.items(), key=lambda kv: -kv[1])[:18]:
    print(f"  {v:7.3f} ms  (p95 {excl_p95[k]:7.3f})  {k}")
if gpu_summary:
    print(f"GPU GL_TIMESTAMP passes (total mean {gpu_summary['total_mean_ms']} ms, {gpu_summary['covered_frames']}/{n} frames):")
    for k, v in sorted(gpu_summary["passes_mean_ms"].items(), key=lambda kv: -kv[1]):
        print(f"  {v:7.3f} ms  {k}")
if prof:
    print("Top cProfile tottime (own ms/f, cum ms/f, calls):")
    for r in out["top_tottime"][:20]:
        print(f"  {r[2]:7.3f}  {r[3]:7.3f}  {r[1]:8d}  {r[0]}")
print("Wrote:", out_path)
if errors:
    print("WARNING errors:", errors)
    raise SystemExit(1)
