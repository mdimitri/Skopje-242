"""Скопје 242 - top-down 3D driving sandbox built from OpenStreetMap data.  Start via run.bat."""
import os, sys
import platform
import re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # embedded Python (._pth) does not add the script folder
import update_files
if update_files.rollback(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))):
    # This file itself may have been replaced. Start from the restored code.
    import subprocess
    subprocess.Popen([sys.executable, *sys.argv])
    os._exit(0)
from texts import TXT  # noqa: E402
import argparse
import json
import math
import os
import queue
import random
import subprocess
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
import gc
import time
import zlib
import traceback

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(errors="backslashreplace")  # redirected Windows consoles may use a legacy code page

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(1, ROOT)                         # project-level packages such as the editable mission briefs

# Installed copies keep their original run.bat across updates. It passes arguments through.
if sys.argv[1:2] == ["sandbox"]:
    sys.argv[1] = "--sandbox"

import gpu_choice

import faulthandler   # noqa: E402 - a native crash (GPU / raylib) leaves a Python stack in logs/crash.log
try:
    os.makedirs(os.path.join(ROOT, "logs"), exist_ok=True)
    for _ln in ("game", "crash"):                    # fresh logs every run; the previous run's stay as *.prev.log
        _lp = os.path.join(ROOT, "logs", _ln + ".log")
        if os.path.exists(_lp):
            os.replace(_lp, os.path.join(ROOT, "logs", _ln + ".prev.log"))
    _crash_f = open(os.path.join(ROOT, "logs", "crash.log"), "a")
    _crash_f.write(time.strftime("--- start %Y-%m-%d %H:%M:%S\n"))
    _crash_f.flush()
    faulthandler.enable(_crash_f, all_threads=True)
    _crash_f.write(f"python {sys.version.split()[0]} {platform.platform()} {platform.machine()}\n")
    _crash_f.flush()

    def _crash_hook(et, ev, tb):                     # import-time and uncaught errors (stderr is gone when run.bat's window closes)
        import traceback as _tb
        _crash_f.write("[uncaught]\n" + "".join(_tb.format_exception(et, ev, tb)))
        _crash_f.flush()
        sys.__excepthook__(et, ev, tb)

    def _thread_hook(a):
        import traceback as _tb
        _crash_f.write(f"[uncaught in thread {getattr(a.thread, 'name', '?')}]\n" + "".join(_tb.format_exception(a.exc_type, a.exc_value, a.exc_traceback)))
        _crash_f.flush()

    sys.excepthook = _crash_hook
    threading.excepthook = _thread_hook
    import atexit
    atexit.register(lambda: (_crash_f.write(time.strftime("--- exit %H:%M:%S (python exit)\n")), _crash_f.flush()))
except Exception:  # noqa: BLE001
    pass

import pyray as rl   # noqa: E402
import font   # noqa: E402


_EARLY_MUSIC = None
_SPLASH_LIVE = [False, 0.0, False]      # [draw the early splash from the profile hook, time of the last draw, drawing now]


def keep_window_alive(on):
    """Poll window events during loading even between frames and GPU batches."""
    if not on:
        sys.setprofile(None)
        return
    last = [time.perf_counter()]

    def hook(frame, event, arg):
        now = time.perf_counter()
        if now - last[0] > 0.05:
            last[0] = now
            font.poll_latch()
            if _SPLASH_LIVE[0] and not _SPLASH_LIVE[2] and now - _SPLASH_LIVE[1] > 0.033:     # the splash and the radio widget stay alive while the heavy imports run
                _SPLASH_LIVE[2] = True
                try:
                    _draw_early_splash()
                except Exception:  # noqa: BLE001 - a drawing hiccup must never stop the loading
                    pass
                finally:
                    _SPLASH_LIVE[1], _SPLASH_LIVE[2] = time.perf_counter(), False

    sys.setprofile(hook)


def loading_task(work, draw):
    """Keep drawing and polling input while a CPU or I/O task runs off the window thread."""
    from concurrent.futures import Future

    result = Future()
    done = threading.Event()

    def run():
        try:
            import cpusched
            cpusched.thread_priority(-1)
            result.set_result(work())
        except BaseException as e:
            result.set_exception(e)
        finally:
            done.set()

    threading.Thread(target=run, daemon=True).start()
    while not result.done():
        deadline = time.monotonic() + 1 / 60
        draw()
        done.wait(max(0.0, deadline - time.monotonic()))
    draw()
    return result.result()


def _draw_early_splash(status="Се вчитува…"):
    import poster

    font.poll_latch()
    if rl.window_should_close():
        raise SystemExit(0)
    W, H = rl.get_screen_width(), rl.get_screen_height()
    rl.begin_drawing()
    poster.draw_splash(W, H)
    if poster.splash() is None:
        font.draw_text("Скопје 242", W // 2 - 150, H // 2 - 40, 56, rl.WHITE)
    font.draw_text(status, (W - font.measure_text(status, 24, "cond")) // 2, H - 60, 24, rl.Color(230, 226, 232, 255), bold="cond")
    if _EARLY_MUSIC is not None:
        _EARLY_MUSIC.widget()
    font.exit_button()
    font.draw_version(W, H)
    font.clear_latch()
    rl.end_drawing()
    if _EARLY_MUSIC is not None:
        _EARLY_MUSIC.update()


def _early_splash():
    """Start the opening cue and paint the splash before importing the rest of the game."""
    args = sys.argv[1:]
    if any(x.split("=")[0] in ("--test", "--sound-dry", "--help", "-h") for x in args):
        return
    gpu_choice.prepare()
    try:
        import cpusched
        cpusched.thread_priority(2)
        import settings as st
        cfg = st.Settings()
        W, H = st.RESOLUTIONS[cfg["resolution"]]
        for i, arg in enumerate(args):
            flag, eq, value = arg.partition("=")
            if flag == "--size":
                W, H = (int(v) for v in (value if eq else args[i + 1]).lower().split("x"))
        rl.set_trace_log_level(rl.LOG_WARNING)
        rl.set_config_flags((0 if os.environ.get("SK242_VSYNC") == "0" else rl.FLAG_VSYNC_HINT) | rl.FLAG_WINDOW_RESIZABLE | (rl.FLAG_MSAA_4X_HINT if cfg["aa"] in (1, 3) else 0))
        rl.init_window(W, H, TXT("main.0002"))
        if not rl.is_window_ready():
            return
        gpu_choice.verify()
        rl.set_exit_key(rl.KEY_NULL)          # Esc must not close the window (the update question uses it for "no")
        import fastrl
        fastrl.hold(True)
        sys.setswitchinterval(0.0005)         # while loading, the window thread gets the interpreter back from a worker thread at once
        keep_window_alive(True)
        import poster
        poster.start_splash()
        font.load()
        rl.begin_drawing()
        poster.draw_splash(W, H)
        font.draw_text("Скопје 242", W // 2 - 100, H // 2 - 20, 40, rl.WHITE)
        font.draw_text("Се вчитува…", W // 2 - 65, H - 50, 20, rl.WHITE)
        rl.end_drawing()
        return cfg
    except Exception:  # noqa: BLE001 - the normal path in main() opens the window if this failed
        keep_window_alive(False)


_EARLY_CFG = _early_splash()



def _import_game():
    """Import the renderer after updates. Windows locks the loaded _frame.pyd until process exit."""
    import numpy  # noqa: F401
    import fastrl  # noqa: F401
    import menu, lobby, actors, bake, night, cockpit, render, hud, liveinspect  # noqa: F401,E401 - these import all the others


import numpy as np   # noqa: E402 - defer heavier imports until the early splash is visible
import fastrl   # noqa: E402,F401 - raw cffi functions behind the plain-argument pyray names (SK242_FASTRL=0 turns it off)

if _EARLY_CFG is not None:
    font.load()
    _draw_early_splash()
    volume = _EARLY_CFG["vol_master"] * _EARLY_CFG["vol_radio"]
    if "--mute" not in sys.argv and volume >= 0.01:
        import loadmusic
        _EARLY_MUSIC = loadmusic.LoadMusic(volume=volume)
    _draw_early_splash()
    _SPLASH_LIVE[0] = True

if _EARLY_CFG is not None and not any(x.split("=")[0] in ("--return-title", "--nomenu", "--size", "--mp-host", "--mp-join", "--sandbox") for x in sys.argv[1:]):
    keep_window_alive(False)                        # the update screens poll and consume their own input
    try:
        import menu as _menu
        import updater
        _menu.set_theme(_EARLY_CFG["theme"])
        if updater.check(lambda work: loading_task(work, _draw_early_splash), _EARLY_MUSIC):
            updater.restart()
            sys.exit(0)
        updater.check_ultra(loading_task, _EARLY_MUSIC, _draw_early_splash)
        if updater.check_cars(loading_task, _EARLY_MUSIC, _draw_early_splash):
            updater.restart()
            sys.exit(0)
        updater.publish_cars()
    except SystemExit:
        raise
    except Exception:  # noqa: BLE001 - the update check must never stop the game from starting
        pass
    finally:
        if rl.is_window_ready():
            keep_window_alive(True)

if _EARLY_CFG is not None:
    keep_window_alive(False)                        # the splash is drawn by the line below; the hook would only slow it down
    loading_task(_import_game, _draw_early_splash)

import frame_native   # noqa: E402

import strings as T   # noqa: E402
import audio as audio_mod   # noqa: E402
import radio as radio_mod   # noqa: E402
import menu as menu_mod   # noqa: E402
import lobby as lobby_mod   # noqa: E402
import savegame   # noqa: E402
from missions.logic import Missions   # noqa: E402
from missions import view as mission_view   # noqa: E402
import runoff   # noqa: E402
import river as river_mod   # noqa: E402
import riverlife   # noqa: E402
import trains   # noqa: E402
import hero_lines   # noqa: E402
import characters   # noqa: E402
import characterart   # noqa: E402
import talk   # noqa: E402
import street_speech   # noqa: E402
import convo   # noqa: E402
import settings as settings_mod   # noqa: E402
import geo as geo_mod   # noqa: E402
import gl3d          # noqa: E402
import renderer_v2
import carmesh       # noqa: E402
import carwear       # noqa: E402
import startcache    # noqa: E402
import surfacepack   # noqa: E402
import present as present_mod   # noqa: E402
import slang         # noqa: E402
import bible_lines   # noqa: E402
import vehicles      # noqa: E402
import works as works_mod   # noqa: E402
import modelpool   # noqa: E402
import crews as crews_mod   # noqa: E402
_SHOT_FRAMES = tuple(int(v) for v in os.environ.get("SK242_SHOT_FRAMES", "").split(",") if v)      # test harness: which frames to save
import soundlib   # noqa: E402
import actors   # noqa: E402
import engine_audio   # noqa: E402
from actors import Body, Sim   # noqa: E402
from bake import PPM, Streamer, bake_overview   # noqa: E402
import bake as bake_mod   # noqa: E402
import fx as fx_mod   # noqa: E402
from fx import Particles, Popups   # noqa: E402
from night import Night   # noqa: E402
from sunshadow import SunShadow, sun_at   # noqa: E402
from places import Places   # noqa: E402
from speech import SpeechWorker   # noqa: E402
import smog   # noqa: E402
import weather as weather_mod   # noqa: E402
import poi as poi_mod   # noqa: E402
import selfie as selfie_mod   # noqa: E402
import cockpit as cockpit_mod   # noqa: E402
import gtchall   # noqa: E402
import terraces   # noqa: E402
import wishes   # noqa: E402
import mallwalk  # noqa: E402
import mall as mall_mod   # noqa: E402
import escride  # noqa: E402
import liveinspect  # noqa: E402 - F8 pause + click-to-inspect, F7 traffic reload
import faces   # noqa: E402
import wantedhud   # noqa: E402
from hud import Hud, build_labels, draw_labels, draw_players, draw_waypoint, draw_escape_markers, draw_gate_markers   # noqa: E402
from render import LOD_PPM, TILT, Frustum, Renderer, gait_cycle   # noqa: E402
from ui import Loader, fatal_screen, retry_screen   # noqa: E402
from world import World, WorldError   # noqa: E402

LOG_DIR = os.path.join(ROOT, "logs")
_SFX = ""
if "--log-suffix" in sys.argv and sys.argv.index("--log-suffix") + 1 < len(sys.argv):      # developer: one log per instance when several run on one PC
    _SFX = "_" + re.sub(r"[^\w.-]", "", sys.argv[sys.argv.index("--log-suffix") + 1])
os.environ["SK242_LOG_SUFFIX"] = _SFX
LOG_FILE = os.path.join(LOG_DIR, "game%s.log" % _SFX)


def log(msg):
    try:
        os.makedirs(LOG_DIR, exist_ok=True)
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(time.strftime("%H:%M:%S ") + msg + "\n")
    except Exception:  # noqa: BLE001
        pass
    print(msg)


class Off:
    """Stands in for an optional part of the city that failed to load: every attribute and call gives this empty, false object."""

    def __init__(self, **known):
        self.__dict__.update(known)

    def __getattr__(self, name):
        if name.startswith("__"):                       # copy / pickle / numpy look for their protocols here
            raise AttributeError(name)
        return self

    def __call__(self, *a, **kw):
        return self

    def __bool__(self):
        return False

    def __len__(self):
        return 0

    def __iter__(self):
        return iter(())


def optional(name, make, **known):
    """make(), or Off when it fails: an extra that cannot load must not stop the game from starting.
    `known`: attributes of the stand-in where empty will not do (a distance)."""
    try:
        return make()
    except Exception:  # noqa: BLE001
        log(f"[game] {name} left out:\n" + traceback.format_exc())
        return Off(**known)


class Guard:
    """Runs a subsystem; repeated failures disable it instead of crashing the whole game."""
    CORE = {"sim", "render", "people and vehicles", "hud", "stream"}   # never given up: tried again every second

    def __init__(self, hud_msg):
        self.errors = {}
        self.streak = {}                                # failures in a row: only these disable a subsystem
        self.disabled = set()
        self.retry = {}                                 # when a disabled CORE part is tried again
        self.msg = hud_msg
        self.ms = {}                                    # this frame's time per subsystem (for the hitch log)

    def run(self, name, fn, *a, **kw):
        t0 = time.perf_counter()
        try:
            return self.part(name, fn, *a, **kw)
        finally:
            self.ms[name] = self.ms.get(name, 0.0) + (time.perf_counter() - t0) * 1000

    def part(self, name, fn, *a, **kw):
        """run() without the timing: for the pieces of a subsystem that is timed as a whole."""
        if name in self.disabled and (name not in self.CORE or time.monotonic() < self.retry[name]):
            return None
        try:
            r = fn(*a, **kw)
            if self.streak:
                self.streak.pop(name, None)             # it works again: a rare hiccup must not add up to a shutdown
                self.disabled.discard(name)
            return r
        except SystemExit:
            raise
        except Exception as e:  # noqa: BLE001
            n = self.errors.get(name, 0) + 1
            self.errors[name] = n
            k = self.streak[name] = self.streak.get(name, 0) + 1
            if n <= 3:
                log(f"[guard] {name} failed ({n}):\n" + traceback.format_exc())
            if frame_native.failed(e):
                self.streak.pop(name, None)             # the Python version gets its own chances
            elif k >= 8:
                if name not in self.disabled:
                    self.disabled.add(name)
                    self.msg((f'{name}' + TXT("main.0001")))
                self.retry[name] = time.monotonic() + 1.0
            return None


# ----------------------------------------------------------------------- world loading with fallbacks
def run_tool(args, loader, stage, max_sec=3600, *, idle_timeout=False):
    """Run a python tool in a subprocess; its `@@{json}` lines drive the splash screen (map, speed, bar).
    Returns 124 for a timeout. For a world bake, the limit applies to time without output."""
    q = queue.Queue()
    env = dict(os.environ, SK242_EVENTS="1", PYTHONIOENCODING="utf-8", PYTHONUNBUFFERED="1")
    proc = subprocess.Popen([sys.executable] + args, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env)

    def reader():
        for raw in iter(proc.stdout.readline, b""):
            line = raw.decode("utf-8", "replace").strip()
            if line:
                q.put(line)
        proc.stdout.close()

    th = threading.Thread(target=reader, daemon=True)
    th.start()
    try:
        t0 = last_output = time.monotonic()
        killed = False
        while True:
            try:
                line = q.get(timeout=0.01)
                last_output = time.monotonic()
                at = line.find("@@")                  # a text progress bar may precede the event on the same line
                if at >= 0:
                    try:
                        loader.event(stage, json.loads(line[at + 2:]))
                    except ValueError:
                        pass
                else:
                    log("[tool] " + line)
                loader.draw()                        # a steady stream of lines must not starve the window of redraws and input
            except queue.Empty:
                loader.draw()
            limit_start = last_output if idle_timeout else t0
            if proc.poll() is None and time.monotonic() - limit_start > max_sec and not killed:
                killed = True
                reason = "without output" if idle_timeout else "total runtime"
                log(f"[tool] {args[0]} exceeded {max_sec}s of {reason} - stopping it")
                proc.kill()
            if proc.poll() is not None and not th.is_alive() and q.empty():
                break
    finally:                                     # window closed / crash: never leave a downloader running behind
        if proc.poll() is None:
            proc.kill()
    rc = 124 if killed else proc.returncode
    log(f"[tool] {args[0]} exit {rc} after {time.monotonic() - t0:.0f}s")
    return rc


def _stale(path, osm):
    """World out of date with its sources (OSM data, build tools)?  Per-stage fingerprints, see tools/stages.py."""
    if not os.path.exists(os.path.join(path, "manifest.json")):
        return True
    tools = os.path.join(ROOT, "tools")
    before = set(sys.modules)
    try:
        sys.path.insert(0, tools)
        import stages
        stale = stages.stale_stages(path, osm)
        if stale:
            log(f"[build] world is stale; stages to rebuild: {', '.join(stale)}")
            return True
        return stages.is_stale(path, osm)
    except Exception as e:  # noqa: BLE001 - cannot tell: rebuild
        log(f"[build] stage check failed ({e}); rebuilding")
        return True
    finally:
        # tools/ has modules named like src/ ones (stations); do not leave them shadowing the game's own
        if tools in sys.path:
            sys.path.remove(tools)
        for m in set(sys.modules) - before:
            origin = getattr(sys.modules.get(m), "__file__", None)
            if origin and os.path.dirname(origin) == tools:
                sys.modules.pop(m, None)


def terrain_ok(osm):
    """terrain.npy exists AND matches the current world box (a file from an older, smaller box made a silently flat city)."""
    try:
        import numpy as np
        g = np.load(os.path.join(osm, "terrain.npy"), mmap_mode="r")
        return g.shape == (int(round(2 * geo_mod.HY / 10.0)) + 1, int(round(2 * geo_mod.HX / 10.0)) + 1)
    except Exception:  # noqa: BLE001
        return False


def _current_world_version(path, key):
    """Check a baked manifest or pack against the source world's version."""
    try:
        with open(path, encoding="utf-8") as f:
            version = json.load(f)[key]
        import ast
        with open(os.path.join(ROOT, "tools", "build_world.py"), encoding="utf-8") as f:
            tree = ast.parse(f.read())
        return any(isinstance(node, ast.Assign) and any(getattr(t, "id", "") == "VERSION" for t in node.targets)
                   and ast.literal_eval(node.value) == version for node in tree.body)
    except (OSError, ValueError, KeyError):
        return False


def plan_needs(a):
    """What has to happen before the game can start? -> {'osm': bool, 'dem': bool, 'build': bool}"""
    if a.demo or a.world:
        return {}
    osm = os.path.join(ROOT, "data", "osm")
    real = os.path.join(ROOT, "data", "cache", "world")
    try:
        box = json.load(open(os.path.join(osm, "box.json")))
    except Exception:  # noqa: BLE001
        box = None
    have = os.path.exists(os.path.join(osm, "roads.json"))
    box_ok = bool(box) and box.get("hx") == geo_mod.HX and box.get("hy") == geo_mod.HY and box.get("fmt") == 2
    # a partial download is completed on the next start, but not on every start (the servers may be down)
    retry = bool(box) and not box.get("complete", True) and time.time() - box.get("t", 0) > 3600
    extras = all(os.path.exists(os.path.join(osm, f)) for f in ("rail.json", "signals.json"))   # trains + real lights
    n = {"osm": a.refresh or not have or not box_ok or retry or (not extras and bool(box) and box.get("complete", True)),
         "dem": not terrain_ok(osm)}
    if not a.refresh and not a.rebuild and (
            _current_world_version(os.path.join(real, "pack.json"), "world_version")
            or _current_world_version(os.path.join(real, "manifest.json"), "version")):
        return {"osm": False, "dem": False, "build": False}      # built world is already at current version: skip slow stages.py hash scan
    n["build"] = n["osm"] or n["dem"] or not os.path.isdir(real) or _stale(real, osm)
    return n


RADIO_PROC = []


def start_radio_fetch(loader):
    """Download the car-radio music in the background (splash shows progress; it keeps going during play)."""
    try:
        env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUNBUFFERED="1")
        proc = subprocess.Popen([sys.executable, "tools/fetch_radio.py"], cwd=ROOT, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, env=env)
        RADIO_PROC.append(proc)
    except Exception as e:  # noqa: BLE001
        log(f"[radio] cannot start the downloader: {e}")
        return

    def reader():
        for raw in iter(proc.stdout.readline, b""):
            line = raw.decode("utf-8", "replace").strip()
            if line.startswith("@@"):
                try:
                    ev = json.loads(line[2:])
                except ValueError:
                    continue
                if ev.get("t") == "radio":
                    loader.radio_count = ev["n"], ev["target"]
            elif line:
                log("[radio] " + line)
        loader.radio_count = None

    threading.Thread(target=reader, daemon=True).start()


DOWNLOAD_ROUNDS = 8


class DownloadError(Exception):
    pass


def ensure_world(arg_world, loader, demo_only=False, refresh=False, need=None, use_pack=True):
    """Load the world; download what is missing; on corruption rebuild; if that fails fall back to the demo city."""
    import shutil
    need = need or {}
    real = arg_world or os.path.join(ROOT, "data", "cache", "world")
    demo = os.path.join(ROOT, "data", "cache", "world_demo")
    osm = os.path.join(ROOT, "data", "osm")
    if refresh:
        shutil.rmtree(real, ignore_errors=True)
        for fn in ("roads", "buildings", "areas", "pois", "places"):
            try:
                os.remove(os.path.join(osm, fn + ".json"))
            except OSError:
                pass
    if demo_only:
        osm = os.path.join(ROOT, "data", "osm_nonexistent")
        real = os.path.join(ROOT, "data", "cache", "nonexistent")

    def attempt(path):
        loader.begin("world")
        reads = queue.SimpleQueue()
        parts = queue.SimpleQueue()
        ultra_pts = queue.SimpleQueue()
        progress = None
        city = loader.show_city(path)

        def part(name, data):
            city.part(name, data)
            parts.put((name, data))

        def report(fraction, note=""):
            nonlocal progress
            progress = fraction, note
            time.sleep(0)                         # let the window handle queued input between decode and index batches

        def read():
            return World(path, report, part, on_ultra=ultra_pts.put, on_read=reads.put)

        read_count = part_count = total = 0

        def draw():
            nonlocal read_count, part_count, total
            while not reads.empty():
                total = reads.get()
                read_count += 1
            while not parts.empty():
                part_count += 1
                loader.world_part(*parts.get())
            while not ultra_pts.empty():
                loader.pulse("ultra", ultra_pts.get(), max_rings=18, radius=22.0, dur=1.15)
            if total and part_count < total:
                loader.rows = [loader.counted("Читање датотеки", read_count, total),
                               loader.counted("Распакување на градот", part_count, total)]
            else:
                loader.rows = []
            latest = progress
            if latest is not None:
                loader.tick(*latest)
            else:
                loader.draw()

        return loading_task(read, draw)

    rebuild = bool(need.get("build"))
    if os.path.isdir(real) and (arg_world or not rebuild) and not demo_only:
        try:
            return attempt(real)
        except WorldError as e:
            loader.warn = "Не можам да ја вчитам зачуваната мапа. Ќе ја подготвам одново."
            log(f"[world] {e}")
            loader.ensure_stage("build", 30)
    if demo_only:
        loader.warn = T.FALLBACK_DEMO
        if not os.path.isdir(demo):
            loader.ensure_stage("build", 30)
            loader.begin("build")
            if run_tool(["tools/make_synthetic_osm.py"], loader, "build") != 0 or run_tool(
                    ["tools/build_world.py", "--src", os.path.join(ROOT, "data", "osm_demo"), "--out", demo], loader, "build") != 0:
                raise WorldError("could not build any world (see logs/game.log)")
            loader.build_finished(record=False)
        return attempt(demo)
    if (use_pack and not refresh and not arg_world and not os.path.isdir(real)
            and _current_world_version(os.path.join(ROOT, "tools", "world_pack.json"), "world_version")):
        loader.ensure_stage("build", 30)
        loader.ensure_stage("pack", 1)                          # the ready-made world (one download); any failure falls back to the OSM build below
        loader.begin("pack")
        if run_tool(["tools/fetch_world.py"], loader, "pack", max_sec=3 * 3600) == 0:
            for k in ("osm", "dem", "build"):
                loader.skip(k)
            try:
                return attempt(real)
            except WorldError as e:
                log(f"[world] downloaded world unusable: {e}")
                shutil.rmtree(real, ignore_errors=True)
        loader.skip("pack")
    # the real map only: a missing piece is fetched again (both downloaders resume from their caches), never replaced by a fake city
    osm_src = os.environ.get("SK242_SOURCE") or settings_mod.MAP_SOURCE_IDS[settings_mod.Settings()["osm_source"] % 3]
    order = [osm_src] + [s for s in ("geofabrik", "overpass", "auto") if s != osm_src]

    def osm_complete():
        try:
            bx = json.load(open(os.path.join(osm, "box.json")))
        except Exception:  # noqa: BLE001
            return False
        return bool(bx.get("complete")) and bx.get("hx") == geo_mod.HX and bx.get("hy") == geo_mod.HY and \
            os.path.exists(os.path.join(osm, "roads.json"))

    dem_file = os.path.join(osm, "terrain.npy")
    if not terrain_ok(osm):
        try:
            os.remove(dem_file)                                       # wrong box: fetch it again
        except OSError:
            pass
    todo_osm = bool(need.get("osm")) or not osm_complete()
    todo_dem = not terrain_ok(osm)
    for rnd in range(1, DOWNLOAD_ROUNDS + 1):
        if not (todo_osm or todo_dem):
            break
        if rnd > 1:
            for left in range(30 * min(rnd - 1, 4), 0, -1):          # growing pause, the splash says why it waits
                loader.warn = T.RETRYING.format(n=rnd, total=DOWNLOAD_ROUNDS, s=left)
                until = time.monotonic() + 1
                while (frame_start := time.monotonic()) < until:
                    loader.draw()
                    time.sleep(max(0.0, min(until, frame_start + 1 / 60) - time.monotonic()))
        loader.warn = T.RETRYING_NOW.format(n=rnd, total=DOWNLOAD_ROUNDS) if rnd > 1 else ""
        if todo_osm:
            loader.begin("osm")
            route = order[(rnd - 1) % len(order)]
            log(f"[osm] download round {rnd} via {route}")
            run_tool(["tools/fetch_osm.py", "--source", route], loader, "osm", max_sec=62 * 60)
            todo_osm = not osm_complete()
        if todo_dem:
            loader.begin("dem")
            run_tool(["tools/fetch_terrain.py"], loader, "dem", max_sec=20 * 60)
            todo_dem = not terrain_ok(osm)
    if todo_osm or todo_dem:
        raise DownloadError(T.DL_FAILED)
    loader.warn = ""
    loader.f["osm"] = loader.f["dem"] = 1.0
    if need.get("build") or not os.path.isdir(real) or need.get("osm") or need.get("dem"):
        loader.ensure_stage("build", 30)
        loader.begin("build")
        if run_tool(["tools/build_world.py", "--src", osm, "--out", real], loader, "build", idle_timeout=True) != 0:
            raise DownloadError(T.BUILD_FAILED)
        loader.build_finished()
    try:
        return attempt(real)
    except WorldError as e:
        log(f"[world] {e}")
        raise DownloadError(T.BUILD_FAILED)


# ----------------------------------------------------------------------- main
def fit_window(w, h):
    """A windowed size that fits the monitor (the game scales its picture to the window, so it need not equal the resolution)."""
    mon = rl.get_current_monitor()
    mw, mh = rl.get_monitor_width(mon), rl.get_monitor_height(mon)
    if mw <= 0 or mh <= 0:
        return w, h
    k = min(1.0, (mw - 40) / w, (mh - 120) / h)
    return int(w * k), int(h * k)


def center_window(w, h):
    mon = rl.get_current_monitor()
    p = rl.get_monitor_position(mon)
    rl.set_window_position(int(p.x + max(0, (rl.get_monitor_width(mon) - w) // 2)), int(p.y + max(30, (rl.get_monitor_height(mon) - h) // 2 - 20)))


def is_borderless():
    return bool(rl.is_window_state(rl.FLAG_BORDERLESS_WINDOWED_MODE))


def set_borderless(on):
    """Fullscreen as a borderless window on the monitor.  Exclusive fullscreen (rl.toggle_fullscreen) changes the
    video mode and made Alt+Tab to other windows unreliable; a borderless window switches like any other window."""
    if is_borderless() != on:
        rl.toggle_borderless_windowed()


def _auto_mp(a):
    """Developer flags --mp-host / --mp-join: a lobby without menus.  Hosts a LAN/loopback room (starts when --mp-players are in, or after
    --start-after seconds) or joins HOST[:PORT]; returns the session once it is playing (None on failure/timeout)."""
    import mp
    import mpnet
    import mpprofile
    pr = mpprofile.Profile("/nonexistent/p.json")
    pr.name = a.name or ("Host" if a.mp_host else "Guest")
    ses = mp.Session(pr)
    if a.mp_host:
        ses.host(internet=False)
        log(f"[mp-dev] hosting on UDP port {ses.net.port}")
    else:
        host, _, port = a.mp_join.partition(":")
        ses.join({"addr": [host or "127.0.0.1", int(port or mpnet.PORT)], "lan": True})
        log(f"[mp-dev] joining {host or '127.0.0.1'}:{port or mpnet.PORT}")
    if a.color >= 0 and a.mp_host:
        ses.set_color(a.color)
    t0, sent = time.monotonic(), False
    while time.monotonic() - t0 < (a.start_after + 30 if a.mp_host else 90) and not rl.window_should_close():
        ses.update()
        if not a.mp_host and ses.state == "lobby" and not sent:
            if a.color >= 0:
                ses.set_color(a.color)
            ses.set_ready(True)
            sent = True
        if a.mp_host and ses.state == "lobby" and (len(ses.players) >= a.mp_players or time.monotonic() - t0 > a.start_after):
            if not ses.players[0].get("ready"):
                ses.set_ready(True)
            time.sleep(0.5)                                  # let the guests see the roster and their ready flags before the start
            ses.start()
        if ses.state == "playing":
            log(f"[mp-dev] playing: {len(ses.players)} players, I am pid {ses.pid}")
            return ses
        if ses.state == "closed":
            break
        rl.begin_drawing()
        rl.clear_background(rl.Color(20, 20, 26, 255))
        font.draw_text(f"dev multiplayer: {ses.state}  players {len(ses.players)}  {ses.error}", 30, 30, 22, rl.WHITE)
        rl.end_drawing()
    log(f"[mp-dev] no game: state {ses.state} {ses.error}")
    return None


def warm_street_cast():
    """Build the CPU-only models used by ambient characters that skip the ordinary pedestrian pool."""
    import heromesh
    import mowart
    from sandboxes.activities.ajvar import city

    for arch in city.crew():
        key = characterart.own_model(arch)
        if key:
            heromesh.rig(key)
            for level in (1, 2, 3):
                heromesh.model(key, level)
    for role in ("Rabotnik", "Parkingar"):
        key = characterart.own_model(vehicles.PED_IDS.index(role))
        heromesh.rig(key)
        mowart.groundskeeper(key)


def warm_startup_models(renderer, cfg, loader, loading):
    """Vehicle, pedestrian and pickup models the first minutes need: made by the model workers, uploaded here."""
    renderer.BUILD_BUDGET = 10 ** 9
    specs = renderer.car_specs(kind for kind in range(vehicles.N) if kind not in vehicles.PEARL_KINDS
                               and (kind < vehicles.FIRST_SKETCH or kind in vehicles.SKETCHED or kind == vehicles.WASHER))
    for a_ in range(vehicles.PED_COUNT):
        fr_list = (0, 1, 12, *range(characterart.WALK_BASE, characterart.WALK_BASE + characterart.GAIT_STEPS, 2),
                   *range(characterart.RUN_BASE, characterart.RUN_BASE + characterart.GAIT_STEPS, 2)) if a_ in vehicles.WALKERS else (0, 1)
        specs.extend(("ped", a_, 0, characterart.lod_frame(frame, 1), 0, 1) for frame in fr_list)
    own_ = ((0, 2, 3, 4, 5, 12, 13, 16, 17, characterart.UMB_IDLE, characterart.UMB_JUMP)
            + tuple(range(characterart.WALK_BASE, characterart.WALK_BASE + characterart.GAIT_STEPS))
            + tuple(range(characterart.RUN_BASE, characterart.RUN_BASE + characterart.GAIT_STEPS))
            + tuple(range(40, 48)) + tuple(range(60, 68)))
    arch_ = characterart.hero_arch(100 + cfg["lik"] % len(characters.LIKOVI))
    own_hero_ = characterart.own_model(arch_)
    if own_hero_:
        import heromesh as _hm
        loading(lambda: [_hm.model(own_hero_, lv_) for lv_ in (1, 2, 3)])
    for frame in own_:
        specs.append(("ped", arch_, 0, characterart.lod_frame(frame, 1), 0, 1))
        if renderer.ped_detail > 1:
            specs.append(("ped", arch_, 0, frame, 0, renderer.ped_detail))
    renderer.warm_models(list(dict.fromkeys(specs)),
                         lambda n, total: loader.tick(.45 + .5 * n / total, f"Модели {n}/{total}"), loading)
    loader.tick(.95, "pickups & weapons")
    renderer.BUILD_BUDGET = type(renderer).BUILD_BUDGET
    renderer.pick_model("burek")
    renderer.pick_model("ajvar")
    renderer.pick_model("cash")
    for _k in ("pistol", "uzi", "shotgun", "kalash", "bat", "knuckles", "chain", "zolja", "machete", "revolver", "smg", "cutters", "fuel"):
        renderer.pick_model(_k)
        loader.draw()
    loader.tick(.98, "Приколки")
    renderer.trailer_m = {}
    for _rk in vehicles.RIGS:
        renderer.trailer_m[_rk] = gl3d.trailer_axles(_rk)
        renderer.trailer_m[_rk, 0] = gl3d.trailer_model(_rk, 0)
        loader.draw()
    renderer.car_models["bus_rear"] = gl3d.bus_rear_model()


def main():
    gpu_choice.prepare()
    ap = argparse.ArgumentParser()
    ap.add_argument("--sandbox", nargs="?", const="", help="sandbox selector or direct activity key")
    ap.add_argument("--world", help="world directory (default data/cache/world)")
    ap.add_argument("--size", default="")
    ap.add_argument("--fullscreen", action="store_true")
    ap.add_argument("--test", type=int, default=0, help="run N scripted frames, print stats, exit")
    ap.add_argument("--shot", default="", help="screenshot path prefix for --test")
    ap.add_argument("--cars", type=int, default=90)
    ap.add_argument("--peds", type=int, default=110)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--zoom", type=float, default=1.0)
    ap.add_argument("--start", default="", help="x,y metres from centre (debug)")
    ap.add_argument("--hour", type=float, default=17.0, help="start time of day (0-24)")
    ap.add_argument("--weather", choices=("", "clear", "cycle", "rain"), default="", help="override weather mode")
    ap.add_argument("--fetch-radio", dest="fetch_radio", action="store_true", help="legacy: download CC music into assets/radio (not needed, put files in music/)")
    ap.add_argument("--mute", action="store_true", help="no sound")
    ap.add_argument("--sound-dry", action="store_true", help="run the sound logic without an audio device and print what would play (library vs fallback)")
    ap.add_argument("--demo", action="store_true", help="offline synthetic demo city")
    ap.add_argument("--refresh", action="store_true", help="re-download the OSM data and rebuild the world")
    ap.add_argument("--rebuild", action="store_true", help="rebuild the world from the downloaded data (the menu's ИЗГРАДИ ГО СВЕТОТ)")
    ap.add_argument("--return-title", action="store_true", help=argparse.SUPPRESS)
    ap.add_argument("--load-slot", type=int, choices=range(1, savegame.SLOTS + 1))
    ap.add_argument("--nomenu", action="store_true", help="skip the start menu")
    # developer flags for scripted multiplayer tests (all off by default): two windows over loopback, screenshots, quit
    ap.add_argument("--mp-host", action="store_true", help="dev: host a multiplayer room without menus (LAN/loopback only)")
    ap.add_argument("--mp-join", default="", metavar="HOST[:PORT]", help="dev: join that host without menus")
    ap.add_argument("--mp-players", type=int, default=2, help="dev: the host starts when this many players are in the room")
    ap.add_argument("--start-after", type=float, default=60.0, help="dev: the host starts after this many seconds even if players are missing")
    ap.add_argument("--hero", type=int, default=-1, help="dev: character index")
    ap.add_argument("--name", default="", help="dev: player name")
    ap.add_argument("--color", type=int, default=-1, help="dev: multiplayer colour 0..3")
    ap.add_argument("--window-pos", default="", metavar="X,Y", help="dev: window position")
    ap.add_argument("--screenshot-after", default="", metavar="SECONDS:PATH", help="dev: save the composed frame once, SECONDS after the game starts")
    ap.add_argument("--quit-after", type=float, default=0.0, help="dev: close the game this many seconds after it starts")
    ap.add_argument("--log-suffix", default="", help="dev: write logs/game_<suffix>.log")
    ap.add_argument("--car", action="store_true", help="start inside the car (default: on foot next to it)")
    ap.add_argument("--walker", action="store_true", help="start on foot next to the car even in --test runs")
    ap.add_argument("--crew", action="store_true", help="dev: start a road-marking crew next to the start point")
    ap.add_argument("--foot", action="store_true", help="start on foot (with --start: at the nearest footpath)")
    ap.add_argument("--deck", action="store_true", help="with --start: stand on the bridge deck if there is one")
    _inv = [x for x in sys.argv[1:] if x.lower().startswith("skopje242:")]       # invite link clicked: skopje242://join/...
    for x in _inv:
        sys.argv.remove(x)
    if _inv:
        menu_mod.MP["invite"] = _inv[0]
    a = ap.parse_args()
    if a.mp_host or a.mp_join:
        a.nomenu = True
    try:
        lobby_mod.register_invite_links()
    except Exception:  # noqa: BLE001 - optional convenience
        pass
    cfg = settings_mod.Settings()
    os.environ.setdefault("SK242_CAR_ULTRA", "1" if cfg["car_quality"] else "0")   # read by carmesh, here and in the model workers
    os.environ.setdefault("SK242_ULTRA_BLD", "1" if cfg["building_quality"] else "0")   # read by world.World (src/ultrabld.py)
    if liveinspect.ON:
        cfg["wanted_on"] = False                        # runDebug.bat: the wanted-level police stay off until switched on in Опции > Дебаг
    W, H = (int(v) for v in a.size.lower().split("x")) if a.size else settings_mod.RESOLUTIONS[cfg["resolution"]]

    rl.set_trace_log_level(rl.LOG_WARNING)
    flags = (0 if os.environ.get("SK242_VSYNC") == "0" else rl.FLAG_VSYNC_HINT) | rl.FLAG_WINDOW_RESIZABLE
    rl.set_config_flags(flags)
    if not rl.is_window_ready():                       # (the early splash may have opened it already)
        rl.init_window(W, H, TXT("main.0002"))
    if not rl.is_window_ready():                       # fallback: no MSAA / vsync
        rl.set_config_flags(rl.FLAG_WINDOW_RESIZABLE)
        rl.init_window(W, H, TXT("main.0003"))
    if os.name == "nt" and not rl.is_window_ready():
        gpu_choice.fail("Не може да се отвори прозорец со OpenGL.", sys.executable)
    gpu_choice.verify()
    log(f"[gpu] {gpu_choice.active or platform.system()}; raylib GL version id {rl.rl_get_version()}; framebuffer {rl.get_render_width()}x{rl.get_render_height()}")
    if not a.size:                                     # a resolution bigger than the monitor: smaller window, the picture is scaled to it
        fw_, fh_ = fit_window(W, H)
        if (fw_, fh_) != (W, H):
            rl.set_window_size(fw_, fh_)
            center_window(fw_, fh_)
    rl.rl_disable_backface_culling()
    font.load()
    if font.ERR or not font._fonts:
        log("[font] Cyrillic font not loaded: " + "; ".join(font.ERR or ["files missing in assets/fonts"]))
    rl.set_exit_key(rl.KEY_NULL)
    if a.fullscreen or cfg["fullscreen"]:
        set_borderless(True)
    rl.set_target_fps(0 if a.test else 144)
    if a.sandbox is not None and a.sandbox != "pigeon":              # the pigeon flies over the city: load it first
        from sandboxes.runtime import manager
        if _EARLY_MUSIC is not None:
            _EARLY_MUSIC.close()
        keep_window_alive(False)
        volume = cfg["vol_master"] * cfg["vol_sfx"] if not a.mute and audio_mod.open_device() else 0.
        manager.run(a.sandbox if a.sandbox in manager.GAMES else None, seed=a.seed, volume=volume)
        rl.close_window()
        return
    gc.set_threshold(50000, 20, 100)                  # world reads create many long-lived objects; avoid full collections during loading
    gc.disable()                                      # ... and none at all until the world is up (halves the world read); re-enabled before 'ready'
    import cpusched
    window_priority = cpusched.thread_priority(2)
    _n = cpusched.game()
    if _n:
        log(f"[cpu] {os.cpu_count()} logical CPUs, {platform.processor() or '?'}; {_n}; window priority {'highest' if window_priority else 'default'}")

    music = None
    if not a.test:                                                     # quiet, "distant radio" music while loading and in the title menu
        import loadmusic
        music = _EARLY_MUSIC or loadmusic.LoadMusic(mute=a.mute or cfg["vol_master"] < 0.01, volume=cfg["vol_master"] * cfg["vol_radio"])
    need = loading_task(lambda: plan_needs(a), _draw_early_splash) if _EARLY_CFG is not None else plan_needs(a)
    aud_job = ThreadPoolExecutor(1, "audio-load").submit(audio_mod.Audio, mute=a.mute, root=ROOT, dry=a.sound_dry)      # alongside the world
    pre = a.sandbox or ""                                              # the title menu's answer, chosen before anything loads
    unbuilt = bool(need) and bool(need.get("osm") or need.get("dem") or not os.path.isdir(os.path.join(ROOT, "data", "cache", "world")))
    manifest = os.path.join(ROOT, "data", "cache", "world", "manifest.json")
    upgrade = bool(need) and os.path.isfile(manifest) and not _current_world_version(manifest, "version")
    if need and not unbuilt:
        need["build"] = upgrade or not os.path.isfile(manifest)
    if a.rebuild or a.refresh or upgrade:
        need["build"] = True
    elif not a.test and not a.nomenu and not pre and (unbuilt or a.return_title):
        menu_mod.set_theme(cfg["theme"])
        menu_mod.WORLD["built"] = not unbuilt
        menu_mod.WORLD["local_build"] = os.path.isdir(os.path.dirname(manifest)) or not _current_world_version(
            os.path.join(ROOT, "tools", "world_pack.json"), "world_version")
        keep_window_alive(False)
        font.clear_latch()
        pre = menu_mod.run(cfg, lambda c: None, False, aud=aud_job.result(), music=music)
        menu_mod.WORLD["built"] = True
        if pre == "quit":
            if music is not None:
                music.close()
            rl.close_window()
            return
        if pre == "rebuild":
            need["build"] = True
    present = present_mod.Present()
    from renderer_v2.reflections import Reflections
    present.reflections = Reflections(present_mod._hdr_target, present_mod._color_target)
    from renderer_v2.resolve import Resolve
    present.resolve = Resolve()
    _SPLASH_LIVE[0] = False                         # the loading screen draws from here on: every step below is on a thread or calls it often
    keep_window_alive(False)
    vsync = rl.is_window_state(rl.FLAG_VSYNC_HINT)
    rl.clear_window_state(rl.FLAG_VSYNC_HINT)       # waiting for the display in every frame would leave no time for the GPU uploads in between
    rl.set_target_fps(0)
    loader = Loader(([("osm", 40)] if need.get("osm") else []) + ([("dem", 8)] if need.get("dem") else []) +
                    ([("build", 30)] if need.get("build") else []) +
                    [("textures", 6), ("world", 12), ("overview", 8), ("city", 8),
                     ("simulation", 5), ("site_meshes", 4), ("chunks", 14)])
    loader.music = music
    loader.background["Звук"] = aud_job, time.time()
    if not need.get("build") and not a.demo:
        loader.preview_city(a.world or os.path.join(ROOT, "data", "cache", "world"))

    def load_while_drawing(work):
        return loading_task(work, loader.draw)

    _lap_t = [time.perf_counter()]

    def lap(name):
        """Log how long the load step that just finished took ([load] lines in logs/game.log)."""
        now = time.perf_counter()
        log(f"[load] {name} {now - _lap_t[0]:.2f}s")
        _lap_t[0] = now

    if a.fetch_radio or os.environ.get("SK242_FETCH_RADIO"):          # the old downloader is off by default: the radio plays music/
        start_radio_fetch(loader)
    # The GPU work that needs no world comes first and alone: next to the world reader both would take twice as long (one interpreter).
    loader.begin("textures")
    fastrl.hold(False)                              # thousands of small draw calls and nobody to share the interpreter with
    try:
        tex = gl3d.build_textures(lambda f: loader.tick(f * .4, "textures"), load_while_drawing)
    except Exception:  # noqa: BLE001
        log("[game] textures failed:\n" + traceback.format_exc())
        img = rl.gen_image_color(4, 4, rl.WHITE)
        t = rl.load_texture_from_image(img)
        tex = {"A": t, "B": t, "roof": t, "white": t, "panel": t, "house": t, "graf": t, "brick": t, "conc": t, "concg": t, "cream": t, "mix": t}
    fastrl.hold(True)
    loader.tick(.4, "Површини")
    surfacepack.select(cfg["material_pack"])
    loader.draw()
    gl3d.ground_detail()
    loader.draw()
    sunshadow = SunShadow(None, None)
    renderer = Renderer(None, None, None)
    if hasattr(frame_native.driver,"bind_geometry"):
        try:
            gl3d.geometry.ACTIVE = gl3d.geometry.Scene()
            frame_native.driver.bind_geometry(gl3d.geometry.ACTIVE)
        except (OSError, RuntimeError, AttributeError) as err:
            log(f"[geometry] source meshes: {err}")
    renderer.ped_detail = cfg["character_detail"] + 1
    renderer.log = log
    loader.tick(.45, "car & pedestrian models")
    warm_startup_models(renderer, cfg, loader, load_while_drawing)
    # Release the burst workers before loading the city. Their imports can
    # otherwise consume the commit space needed by the courtyard workers.
    if modelpool._WORKERS > 4:
        modelpool.stop()
    gl3d.umbrella_models(loader.draw)
    if not (a.demo or a.mp_host or a.mp_join):
        from sandboxes.activities.ajvar import street as ajvar_street
        ajvar_street.prepare(renderer.ajvar_models, loader.draw)
    lap("textures and startup models")

    while True:
        try:
            world = ensure_world(a.world, loader, a.demo, a.refresh, need, use_pack=not a.rebuild)
            break
        except DownloadError as e:                     # never a fake city: say what is wrong and offer another try
            log(f"[world] {e}")
            if not retry_screen(T.DL_TITLE, [str(e)]):
                raise SystemExit(1)
            need = plan_needs(a)
            need["osm"] = need["build"] = True
            loader.warn = ""
    log(f"[game] world: {len(world.buildings)} buildings, {len(world.roads)} roads, {len(world.edges)} edges, "
        f"{len(world.trees)} trees, {len(world.parked)} parked cars")
    lap("world read (pickles, collision, graph)")
    log("[load] world read parts: " + ", ".join(f"{k} {v:.2f}s" for k, v in getattr(world, "load_times", {}).items()))

    loader.begin("overview")
    t0 = time.time()
    try:
        overview, ov_size = bake_overview(world, 5120, os.path.join(world.path, "overview"), loader.tick, load_while_drawing)
    except Exception:  # noqa: BLE001 - fallback: tiny blank map
        log("[game] overview failed:\n" + traceback.format_exc())
        img = rl.gen_image_color(512, int(512 * world.hy / world.hx), rl.Color(201, 196, 182, 255))
        overview, ov_size = rl.load_texture_from_image(img), 512
        rl.unload_image(img)
    log(f"[game] overview {ov_size}px in {time.time() - t0:.1f}s")

    loader.begin("city")
    _t = time.perf_counter()
    import cityjobs

    tree_jobs = []

    # Independent work can overlap the layout and paving workers.
    import binart
    with ThreadPoolExecutor(2, "tree-load") as trees:
        bin_pixels = trees.submit(binart.weathered)
        if getattr(world, "version", 0) >= bake_mod.TREES_FROM:
            import treegen
            for label, work in (("Модели на дрвјата", treegen.warm), ("Лисја", fx_mod.warm_leaf_atlas)):
                job = trees.submit(work)
                tree_jobs.append(job)
                loader.background[label] = job, time.time()
        if "courtyard" in tex:
            import yardground
            import pathwear
            from shapely.errors import GEOSException
            points = queue.SimpleQueue()
            yards = ("Проверка на дворовите", 0, None, .05, 0)
            paving = ("Проверка на тротоарите", 0, None)

            def yard_stage(stage, done, total):
                nonlocal yards
                label, base, span = {
                    "read": ("Читање на дворовите од диск", .05, .01),
                    "layout": ("Обнова на плановите на дворовите", .06, .07),
                    "pave": ("Поплочување на дворовите", .13, .02),
                    "validate": ("Проверка на дворовите", .15, .02),
                }[stage]
                yards = label, done, total, base, span

            def yard_count(done, total):
                nonlocal yards
                yards = "Обнова на дворовите" if total else "Дворови од кеш", done, total, .17, .18

            def paving_count(done, total):
                nonlocal paving
                paving = "Обнова на тротоарите", done, total

            def paving_check(done, total):
                nonlocal paving
                paving = "Проверка на тротоарите", done, total

            def prepare_pages():
                limit = cityjobs.worker_limit()
                log(f"[load] city workers: up to {limit}, performance cores first")
                with cityjobs.workers(limit) as pool, ThreadPoolExecutor(1) as thread:
                    def wear():
                        nonlocal paving
                        try:
                            made = pathwear.prepare(world, paving_count, pool, lambda k: points.put(("paving", k)),
                                                    paving_check, log)
                        except GEOSException:
                            log("[load] paving failed: " + traceback.format_exc())
                            paving = "Тротоари без траги од користење", 0, 1
                            return
                        if made is None:
                            log("[load] paving cache not saved")
                            paving = "Тротоарите не се зачувани", 0, 1
                            return
                        if not made:
                            paving = "Тротоари од кеш" if world._paving[1] else "Тротоари", 0, 0

                    task = thread.submit(wear)
                    yardground.prepare_city(world, yard_count, pool, lambda k: points.put(("yards", k)), yard_stage, log)
                    task.result()

            def draw_pages():
                batches = {}
                while not points.empty():
                    layer, (x, y) = points.get()
                    batches.setdefault(layer, []).append(((x + .5) * world.chunk, (y + .5) * world.chunk))
                for layer, batch in batches.items():
                    loader.pulse(layer, batch, max_rings=4, radius=9., dur=.55)
                name, done, total, base, span = yards
                loader.rows = [loader.counted(name, done, total), loader.counted(*paving)]
                y, p = (row[1] or 0 for row in loader.rows)
                loader.tick(base + span * y + .25 * p)

            loading_task(prepare_pages, draw_pages)
            loader.rows = []
        for job in tree_jobs:
            load_while_drawing(job.result)
        binart.warm(load_while_drawing(bin_pixels.result))
        del bin_pixels
    _t = time.perf_counter()
    if not a.demo:
        world.lawns = {}
    streamer = Streamer(world, tex)
    log(f"[load] Streamer {time.perf_counter() - _t:.2f}s"); _t = time.perf_counter()
    cfg["material_pack"] = streamer.set_texture_pack(cfg["material_pack"])
    log(f"[load] texture pack {time.perf_counter() - _t:.2f}s"); _t = time.perf_counter()
    renderer.w, renderer.st, renderer.overview = world, streamer, overview
    sunshadow.world, sunshadow.st = world, streamer
    loader.tick(.60, "overview mesh")
    _t = time.perf_counter()
    renderer.build_overview()
    log(f"[load] overview mesh {time.perf_counter() - _t:.2f}s")
    import farview
    renderer.farview = farview.FarView(world, tex.get("A"), tex)
    if renderer.farview.skyline and renderer.farview.skyline.gpu and hasattr(frame_native.kernels,"static_nodes"):
        from renderer_v2.clusters import StaticDraw
        try:
            streamer.hierarchy = StaticDraw()
        except RuntimeError as err:
            log(f"[clusters] direct mesh fallback: {err}")
    sky_pts = queue.SimpleQueue()
    sky_prog = [None]
    sky_counts = queue.SimpleQueue()
    sky_rows = {}

    def counts(layer, done, total):
        sky_counts.put((layer, done, total))

    def _fv_draw():
        while not sky_pts.empty():
            loader.pulse("skyline", sky_pts.get(), max_rings=10, radius=16.0, dur=0.85)
        while not sky_counts.empty():
            layer, done, total = sky_counts.get()
            name = "Згради на хоризонтот" if layer == "skyline" else "Далечни дрвја"
            sky_rows[layer] = name, done, total
        if sky_rows:
            loader.rows = [loader.counted(*row) for row in sky_rows.values()]
            loader.tick(.65 + .25 * sum(row[1] for row in loader.rows) / len(loader.rows))
        elif sky_prog[0] is not None:
            loader.tick(*sky_prog[0])
        else:
            loader.draw()

    from renderer_v2 import irradiance
    with ThreadPoolExecutor(2, thread_name_prefix="city-prep") as prep:
        sky_light = prep.submit(irradiance.inputs, world)
        cast = None if a.demo or a.mp_host or a.mp_join else prep.submit(warm_street_cast)
        loader.background["Осветлување на небото"] = sky_light, time.time()
        roots = loading_task(
            lambda: renderer.farview.root_arrays(
                progress=lambda f, note="": sky_prog.__setitem__(0, (.65 + .25 * f, note)),
                on_points=sky_pts.put, on_counts=counts,
            ),
            _fv_draw,
        )
        loader.rows = []
        loader.tick(.90, "Модели на хоризонтот")
        renderer.farview.install_roots(roots, loader.draw)
        if renderer.foothills is not None and renderer.farview.terrain:
            gl3d.set_texture(renderer.foothills,renderer.farview.terrain)
        log(f"[load] {len(roots)} resident building batches")
        del roots
        loader.tick(.95, "Осветлување на небото")
        loader.background.pop("Осветлување на небото", None)
        sky_inputs = load_while_drawing(sky_light.result)
        atlas = present.reflections.target.texture
        if atlas.format == rl.PIXELFORMAT_UNCOMPRESSED_R16G16B16A16:
            try:
                irradiance.project_gpu(atlas, *sky_inputs)
                present.reflections.pitch = sky_inputs[-1]
                log("[load] sky lighting baked on GPU")
            except RuntimeError as exc:
                log(f"[load] sky lighting CPU fallback: {exc}")
                present.reflections.install_sky(*load_while_drawing(lambda: irradiance.project(*sky_inputs)))
        if cast is not None:
            load_while_drawing(cast.result)
        del sky_inputs, sky_light
    rng = random.Random(a.seed)
    loader.begin("simulation")
    import traffic_tuning
    traffic_tuning.startup(world, log)                    # traffic_tuning.json from the traffic lab, if there is one
    try:
        sim = load_while_drawing(lambda: Sim(world, rng, a.cars, a.peds))
    except Exception as e:  # noqa: BLE001 - an old built world the new code cannot use: rebuild it instead of crashing
        real_ = os.path.join(ROOT, "data", "cache", "world")
        if a.rebuild or a.world or a.demo or not _stale(real_, os.path.join(ROOT, "data", "osm")):
            raise
        log(f"[build] the saved world is out of date and unusable ({e!r}); restarting with a rebuild")
        rl.close_window()
        os.execv(sys.executable, [sys.executable] + sys.argv + ["--rebuild"])
    loader.tick(.2, "pavement grid")
    load_while_drawing(lambda: (world.kerb(0.0, 0.0), world.warm_near(sim.car.x, sim.car.y, 320.0)))
    loader.tick(.3, "emergency routing")
    load_while_drawing(sim.services._graph)
    sim.car.color = -1                                   # the player's own car gets racing stripes
    lap("Sim + pavement grid + emergency routing")
    renderer.warm_models(renderer.car_specs(vehicles.cars_near(sim.car.x, sim.car.y, renderer.CARS_AHEAD)),
                         lambda n, total: loader.tick(.35 + .2 * n / total, f"car models {n}/{total}"), load_while_drawing, "streetcars")
    lap("models of the cars around")
    sim.clock.hour = (a.hour if a.test or "--hour" in sys.argv else cfg["hour"]) % 24.0
    streamer.clock = sim.clock
    sim.auto_respawn = bool(a.test)
    loader.tick(.55, "traffic lights")
    lights = traffic_tuning.signals_for(world)
    sim.traffic.signals = sim.lights = lights
    import junctiongate
    junctiongate._index(sim)  # before the first bus or emergency vehicle needs it
    import trafficproc
    sim.tproc = None

    def start_workers():
        """AI traffic and model building on other cores; their worlds load meanwhile."""
        modelpool.set_gameplay_mode()
        tproc = trafficproc.start(sim, world, report=log)
        if tproc is not None:
            tproc.ready_later()
        sim.tproc = tproc
    loader.tick(.60, "sound")
    aud = load_while_drawing(aud_job.result)
    from monument_talk import Encounter
    import walk_crosshair
    monuments = Encounter(world)
    print(f"[game] traffic lights: {len(lights.items)} signal heads")                     # test runs have nobody to press R
    print(f"[sound] library: {len(aud.lib)} sounds found, {aud.req[0]} new request files in sound_requests/ ({aud.req[2]} of {aud.req[1]} sounds done)")
    with ThreadPoolExecutor(1, "sound-map") as sounds:
        biomes = sounds.submit(soundlib.Biomes, world)
        loader.background["Звучна мапа"] = biomes, time.time()
        loader.tick(.70, "Улично осветлување")
        night = load_while_drawing(lambda: Night(world))
        try:
            bio = load_while_drawing(biomes.result)
        except Exception as e_:  # noqa: BLE001
            print("[sound] no biome map:", e_)
            bio = None
    car_radio = radio_mod.Radio(aud)
    from chase_music import ChaseMusic
    chase_music = ChaseMusic(ROOT, aud)
    radio_car_ = None
    import loadmusic as _lm
    radio_view = _lm.CarRadioView(car_radio)                    # the same radio button as in the menus, at the same top-left spot
    cabin_music = radio_mod.CabinMusic(aud, car_radio)
    spk = SpeechWorker()
    if getattr(world, "lamps", None):
        step_l = max(1, len(world.lamps) // 550)
        loader.pulse("lamps", [l[:2] for l in world.lamps[::step_l]], max_rings=12, radius=14.0, dur=0.9)
    lap("sound + night")
    night.st = streamer
    renderer.lamp_cells = night.cells
    renderer.lamp_strength = night.shadow_strength
    loader.tick(.78, "Градски превоз")
    places = Places(world)
    sim.places = places
    import transit
    _osm = os.environ.get("SK242_OSM_DIR") or os.path.join(ROOT, "data", "osm")
    if not (transit.current(_osm) and os.path.exists(os.path.join(_osm, "map_pois.json"))):
        try:                                               # bus lines + map POIs from the cached country file (once)
            r_ = load_while_drawing(lambda: subprocess.run([sys.executable, os.path.join(ROOT, "tools", "fetch_extras.py")],
                                                           capture_output=True, text=True, timeout=300))
            print((r_.stdout + r_.stderr).strip()[-600:])
        except Exception as e_:  # noqa: BLE001 - buses / markers are optional
            print(f"[game] extras skipped: {e_}")
    sim.transit = optional("transit", lambda: load_while_drawing(lambda: transit.Transit(sim, _osm)))
    if getattr(sim.transit, "stops", None):
        s_pts = [(s[0], s[1]) if isinstance(s, (tuple, list)) else (s["x"], s["y"]) for s in sim.transit.stops]
        loader.pulse("transit", s_pts, max_rings=10, radius=14.0, dur=0.85)
    log(f"[game] city buses: {len(sim.transit.lines)} JSP lines, {len(sim.transit.stops)} stops")
    lap("transit")
    import kids as kids_mod
    loader.tick(.85, "Жители")
    sim.kids = optional("kids", lambda: load_while_drawing(lambda: kids_mod.Kids(sim)))
    log(f"[game] playgrounds / schools / pitches: {len(sim.kids.sites)}")
    lap("kids")
    import dogs as dogs_mod
    sim.dogs = optional("dogs", lambda: dogs_mod.Dogs(sim))
    import birds as birds_mod
    sim.birds = optional("birds", lambda: birds_mod.Birds(sim))
    import rentals
    sim.rentals = optional("rentals", lambda: rentals.Rentals(sim))
    log(f"[game] rental e-scooters: {len(sim.rentals.spots)}")
    sim.works = optional("works", lambda: works_mod.Works(sim), nearest=lambda x, y: 1e9)
    log(f"[game] building sites: {len(sim.works.sites)}")
    lap("dogs/birds/rentals/works")
    sim.crews = crews_mod.Crews(sim)
    sim.crews.enabled = lambda: bool(cfg["road_crews"])
    pend_say = {}
    cop_glows = []                                         # [x, y, time] of recent police shouts (wantedhud.draw_glow)
    say_state = {"t": -9.0, "sup_until": 0.0, "prio": False}
    flags = {"labels": True}

    hour_set = [cfg["hour"]]

    def apply_cfg(c, first=False):
        """Push the menu settings into the running game."""
        import hudkit as _hk
        _hk.set_style(c.get("hud_style", 0))
        aud.master = 0.0 if a.mute else c["vol_master"]
        _vs = getattr(menu_mod.MP.get("session"), "voice", None)
        if _vs is not None:
            _vs.apply(c)
        aud.bus.update({"sfx": c["vol_sfx"], "engine": c["vol_engine"], "traffic": c["vol_engine"] * c.get("vol_traffic", 0.5), "ambient": c["vol_ambient"], "speech": c["vol_speech"]})
        if not first and c["hour"] != hour_set[0]:      # only when the slider moved: any other setting (street view...) used to snap the clock back to the saved hour
            sim.clock.hour = c["hour"]
        hour_set[0] = c["hour"]
        sim.clock.speed = c.time_mult
        sim.adrenaline = c["adrenaline"]
        chase_music.set_volume(c["vol_chase"])
        sim.dens_traffic, sim.dens_peds = c.traffic_mult, c.ped_mult
        sim.services.amb_on, sim.services.fire_on = c["ambulance"], c["fire"]
        spk.set_engine(c["voice"])
        spk.set_colour(c["voice_colour"])
        spk.set_speed(settings_mod.SPEECH_SPEEDS[c["speech_speed"] % len(settings_mod.SPEECH_SPEEDS)])
        sim.aggro, sim.lang = c["aggro"], c["lang"]
        sim.lane_assist_on = c["lane_assist"]
        sim.lane_assist.level = c["lane_assist_str"]
        actors.STEER_SENS[0] = max(0.1, min(2.0, c["steer_sens"]))        # saved values from the 0.3-3.0 slider are clamped to 0.1-2.0
        sim.speech_freq = settings_mod.SPEECH_FREQ[c["speech_freq"] % len(settings_mod.SPEECH_FREQ)]
        if getattr(sim, "places", None) is not None:
            sim.places.lang = c["lang"]
        d = c["detail"]
        renderer.ped_detail = c["character_detail"] + 1
        renderer.shadows = d >= 1
        sunshadow.enabled = d >= 1
        flags["labels"] = d >= 1 and c["labels"]
        particles.max = (250, 600, 900)[d]
        night.detail = d
        streamer.detail = d                       # facade relief / clutter of the photo-fitted buildings (bake.py)
        c["material_pack"] = streamer.set_texture_pack(c["material_pack"])
        if not a.test:
            if is_borderless() != bool(c["fullscreen"]):
                set_borderless(bool(c["fullscreen"]))
            elif not c["fullscreen"] and not a.size:
                w_, h_ = fit_window(*settings_mod.RESOLUTIONS[c["resolution"]])
                if (rl.get_screen_width(), rl.get_screen_height()) != (w_, h_):
                    rl.set_window_size(w_, h_)
                    center_window(w_, h_)
    if a.start:
        q = world.nearest_drive_point(*(float(v) for v in a.start.split(",")))
        if q:
            sim.car.x, sim.car.y, sim.car.h = q
            sim.car.az = world.level(q[0], q[1], 1e9)          # on the bridge deck if there is one
            sim.car.lx, sim.car.ly = q[0], q[1]
            sim.safe = q
    if a.foot:
        sim.exit_car()
        if a.start:
            x_, y_ = (float(v) for v in a.start.split(","))
            nw = world.nearest_walk_point(x_, y_, 150)
            if nw:
                x_, y_, _dx, _dy = world.edge_point(world.edges[nw[0]], nw[1])
            wk_ = sim.walker
            wk_.x, wk_.y = x_, y_
            wk_.lx, wk_.ly = x_, y_
            wk_.az = world.level(x_, y_, 1e9) if a.deck else world.ground_y(x_, y_)
            sim.safe, sim.safe_z = (x_, y_, 0.0), wk_.az
    if a.crew:
        cv_ = sim.crews.spawn_near(sim.car.x if sim.mode == "car" else sim.walker.x, sim.car.y if sim.mode == "car" else sim.walker.y)
        log(f"[game] road crew: {'started on edge %d' % cv_.ei if cv_ else 'no suitable street'}")
    loader.tick(.92, "Ознаки на мапата")
    labels = load_while_drawing(lambda: build_labels(world))
    particles, popups = Particles(random.Random(5)), Popups()
    gains = fx_mod.Gains()
    fx_mod.GROUND = world.ground_y
    fx_mod.warm_particles()
    from maplayers import Layers
    hud = Hud(world, overview, ov_size)
    hud.layers = Layers(cfg)
    sim.missions = Missions(world)
    import fieldgear
    sim.kit = fieldgear.Kit(())
    from missions.gps import MissionGPS
    sim.mission_gps = MissionGPS(world)
    mission_briefing = mission_view.Briefing()
    mission_say_key = None
    mission_audio_ducked = False
    try:                                                   # faint points of interest on the maps
        with open(os.path.join(os.environ.get("SK242_OSM_DIR") or os.path.join(ROOT, "data", "osm"), "map_pois.json"), encoding="utf-8") as f_:
            hud.pois = [p_ for p_ in json.load(f_) if isinstance(p_, list) and len(p_) == 4]
    except (OSError, ValueError):
        hud.pois = []
    print(f"[game] map points of interest: {len(hud.pois)}")
    loader.plot("pois", [p_[:2] for p_ in hud.pois])
    load_while_drawing(lambda: sim.dogs.add_pois(hud.pois))
    try:                                                   # police stations and army barracks: fences, guards, vehicles
        import compounds as compounds_mod
        sim.compounds = load_while_drawing(lambda: compounds_mod.Compounds(sim, hud.pois, _osm))
        if sim.compounds and getattr(sim.compounds, "list", None):
            c_pts = [((c.bb[0] + c.bb[2]) * 0.5, (c.bb[1] + c.bb[3]) * 0.5) for c in sim.compounds.list if getattr(c, "bb", None)]
            loader.pulse("compounds", c_pts, max_rings=10, radius=20.0, dur=1.0)
    except Exception as e_:  # noqa: BLE001 - the game runs without them
        log(f"[game] compounds failed: {e_!r}")
        sim.compounds = None
    try:                                                   # six-star wanted level (wanted.py)
        import wanted as wanted_mod
        sim.wanted = load_while_drawing(lambda: wanted_mod.Wanted(sim))
        sim.wanted.log = log
    except Exception as e_:  # noqa: BLE001 - the game runs without it
        log(f"[game] wanted level failed: {e_!r}")
        sim.wanted = None
    chase_music.wanted = sim.wanted
    try:                                                   # map: a few legend areas instead of the POI dots
        import maplegend
        hud.sites = load_while_drawing(lambda: maplegend.build(sim, hud.pois, sim.compounds))
        hud.boundaries = tuple(site for site in hud.sites if site[4] or site[5])
    except Exception as e_:  # noqa: BLE001
        log(f"[game] map legend failed: {e_!r}")
    log(f"[game] stray dog hubs (kiosks, food places): {sum(len(v) for v in sim.dogs.hubs.values())}")
    labels += [(nm_, x_, world.th(x_, y_) + 3.3, y_, "poi:" + c_) for x_, y_, c_, nm_ in hud.pois if nm_]      # (th: ground_y would work out the road surface at 3000 places)
    hud.markers = [(p[0], p[1], p[2]) for p in places.list]
    gate_pl_ = sim.compounds.gate_pois() if getattr(sim, "compounds", None) is not None else []
    hud.pois = hud.pois + [p_ for p_, _m in gate_pl_]          # police / barracks gates: a walk-up place each
    labels += load_while_drawing(lambda: [(p_[3], p_[0], world.ground_y(p_[0], p_[1]) + 3.2, p_[1], "poi:" + p_[2]) for p_, _m in gate_pl_])
    load_while_drawing(lambda: hud.layers.prepare(hud, sim))
    hud.layers.texture = rl.load_texture(os.path.join(ROOT, "assets", "map_icons.png"))
    pois = poi_mod.Pois(hud.pois)                           # walk-in places with a 1-4 tooltip
    for p_, m_ in gate_pl_:
        pois._menus[(p_[0], p_[1])] = m_
    import npclife
    sim.npc_life = optional("npc life", lambda: npclife.NpcLife(sim, hud.pois))
    selfie = selfie_mod.Selfie(ROOT)
    selfie.terrain_horizon = renderer.foothills is not None
    cockpit = cockpit_mod.Cockpit(ROOT)
    gtc = gtchall.load(world) or mall_mod.Mall(world)
    if gtc.walk_in:
        gtc.open_shops(pois)
    cafes = optional("terraces", lambda: terraces.Terraces(world))
    vardar = optional("river", lambda: river_mod.River(world))
    afloat = optional("riverlife", lambda: riverlife.RiverLife(world, vardar))
    renderer.riverlife = afloat
    coins = optional("wishes", lambda: wishes.Wishes(world))
    malls = optional("malls", lambda: mallwalk.load(world, gtc, pois))
    sim.peds.hall = malls.in_hall if malls.enabled else None
    guard = Guard(lambda m: hud.set_banner(m, 5))
    renderer.part = guard.part
    for line in frame_native.notes:
        log(line)
    apply_cfg(cfg, True)

    S = world.chunk
    sx, sy = sim.car.x, sim.car.y

    def want_list(cx_, cz_, ppm_, sw_, sh_, pad):
        kk = 1.0 + (35.0 / ((sh_ / 2) / (ppm_ * math.tan(math.radians(38.0 / 2)))) if world.hilly else 0.0)
        hw, hh = sw_ / (2 * ppm_) * kk + pad, sh_ / (2 * ppm_) * kk + pad
        x0, x1 = math.floor((cx_ - hw) / S), math.floor((cx_ + hw) / S)
        y0, y1 = math.floor((cz_ - hh) / S), math.floor((cz_ + hh) / S)
        ks = [(cx, cy) for cx in range(x0, x1 + 1) for cy in range(y0, y1 + 1) if (cx, cy) in world.chunks or True]
        lx, ly = int(world.hx // S) + 1, int(world.hy // S) + 1
        ks = [k for k in ks if -lx <= k[0] < lx and -ly <= k[1] < ly]
        ks.sort(key=lambda c: (c[0] * S + S / 2 - cx_) ** 2 + (c[1] * S + S / 2 - cz_) ** 2)
        return ks

    _rw_cache = [None]
    last_stream_eye = None
    fast_until = 0.
    traffic_lod = 1.

    def ring_want(x_, z_, far, near, mid=1e18, cam_=None):
        """Chunks round (x_, z_): first the visible ones nearer than far (gap to the chunk's nearest point), then, so that nothing has to load
        in plain sight, the rest of that circle (behind the camera) and one more ring of chunks around it. Nearest centre first, as
        [want_list(x_, z_, 1.0, 2 far, 2 far, 0) filtered by gap < far], {gap >= near}, {gap >= mid} - in numpy (the demo
        ring is ~2000 chunks: the per-key Python version cost ~5 ms a frame). Cached while camera barely moves."""
        if cam_ is not None:
            cfx = cam_.target.x - cam_.position.x
            cfy = cam_.target.y - cam_.position.y
            cfz = cam_.target.z - cam_.position.z
            cfl = math.sqrt(cfx * cfx + cfy * cfy + cfz * cfz) or 1.0
            fwd = (cfx / cfl, cfy / cfl, cfz / cfl)
        else:
            fwd = None
        prev = _rw_cache[0]
        if prev is not None:
            px_, pz_, pfar, pnear, pmid, pfwd, pres = prev
            if (pfar == far and pnear == near and pmid == mid
                    and (x_ - px_) ** 2 + (z_ - pz_) ** 2 < 64.0
                    and (fwd is None or (pfwd is not None and fwd[0] * pfwd[0] + fwd[1] * pfwd[1] + fwd[2] * pfwd[2] > 0.999))):
                return pres
        ahead = far + S
        kk = 1.0 + (35.0 / (far / math.tan(math.radians(38.0 / 2))) if world.hilly else 0.0)
        hw = ahead * kk
        x0, x1 = math.floor((x_ - hw) / S), math.floor((x_ + hw) / S)
        y0, y1 = math.floor((z_ - hw) / S), math.floor((z_ + hw) / S)
        lx, ly = int(world.hx // S) + 1, int(world.hy // S) + 1
        CX, CY = np.meshgrid(np.arange(max(x0, -lx), min(x1, lx - 1) + 1), np.arange(max(y0, -ly), min(y1, ly - 1) + 1), indexing="ij")
        CX, CY = CX.ravel(), CY.ravel()
        gx = np.maximum(np.maximum(CX * S - x_, 0), x_ - (CX + 1) * S)
        gy = np.maximum(np.maximum(CY * S - z_, 0), z_ - (CY + 1) * S)
        gap = np.hypot(gx, gy)
        d2 = (CX * S + S / 2 - x_) ** 2 + (CY * S + S / 2 - z_) ** 2
        o = np.flatnonzero(gap < far)
        if cam_ is not None and len(o):
            fr = Frustum(cam_, rl.get_render_width() / max(1, rl.get_render_height()), far)
            tx = getattr(world, "tgrid", None)
            if tx is not None and getattr(world, "tstep", 0) > 0:
                ix = np.clip(np.rint((CX[o] * S + S / 2 + world.hx) / world.tstep).astype(int), 0, tx.shape[1] - 1)
                iy = np.clip(np.rint((CY[o] * S + S / 2 + world.hy) / world.tstep).astype(int), 0, tx.shape[0] - 1)
                ground = tx[iy, ix]
            else:
                ground = np.full(len(o), cam_.target.y)
            spheres = np.column_stack((CX[o] * S + S / 2, ground, CY[o] * S + S / 2, np.full(len(o), S * 0.9 + 35.0)))
            o = o[fr.spheres(spheres)]
        seen = np.zeros(len(gap), bool)
        seen[o] = True
        o = np.flatnonzero(gap < ahead)
        o = o[np.lexsort((d2[o], ~seen[o]))]
        ks = list(zip(CX[o].tolist(), CY[o].tolist()))
        g = gap[o]
        lite = {k for k, v in zip(ks, (g >= near).tolist()) if v}
        farset = {k for k, v in zip(ks, (g >= mid).tolist()) if v}
        if cam_ is not None and (fronts := getattr(getattr(world,"_ultra",None),"fronts",None)):
            from renderer_v2.streaming import prioritize
            ks = prioritize(ks, fronts, x_, z_)
        res = (ks, lite, farset)
        _rw_cache[0] = (x_, z_, far, near, mid, fwd, res)
        return res

    sites = sim.compounds is not None and bool(sim.compounds.list)
    stairs = getattr(sim, "heli_stairs", None)
    if sites or stairs:
        import compoundart
        loader.begin("site_meshes")
        started = time.perf_counter()
        try:
            if sites:
                renderer.cmp_art = compoundart.Art()
                renderer.cmp_art.prepare(sim.compounds, world, lambda f: loader.tick(f * 0.9), load_while_drawing)
            if stairs:
                steel = load_while_drawing(lambda: startcache.cached(world, "stairs", (gl3d.stairs_arrays, gl3d.box_faces, gl3d.grid_face, gl3d._shade),
                                                                     lambda: gl3d.stairs_arrays(stairs), repr(stairs)))
                renderer._stairs_m = gl3d.stairs_model(stairs, steel)
            loader.tick(1.0)
            log(f"[game] site meshes prepared during loading in {time.perf_counter() - started:.2f}s")
        except Exception:  # noqa: BLE001 - the renderer can build an individual model lazily if preparation failed
            log("[game] site mesh preparation failed:\n" + traceback.format_exc())
    else:
        loader.skip("site_meshes")
    loader.begin("chunks")
    first = want_list(sx, sy, 7.0, W, H, 30)[:40]
    # Warm the street ring, including the behind-camera prefetch that was
    # previously first requested during the opening frames.
    streamer.focus = (sx,sy)
    if streamer.building_stream:
        streamer.building_stream.eye = (sx,world.ground_y(sx,sy)+3.,sy)
    street = ring_want(sx,sy,selfie_mod.VIEW*1.35,selfie_mod.VIEW)[0]
    first = list(dict.fromkeys(first+street))
    loader.plan_tiles(T.STAGE["chunks"], S, first)
    loader.zoom(sx, sy, 900.0)
    for key in first:
        loader.tile_state(key, "active")
    done_keys = set()
    total_chunks = max(1, len(first) + int(bool(a.test or a.nomenu)))
    while len(done_keys) < len(first):
        pending = [k for k in first if k not in done_keys]
        streamer.update(pending, True, 8.0)
        progressed = False
        for key in pending:
            if key in streamer.bad or (key in streamer.ground and (key not in world.chunks or key in streamer.meshes)):
                done_keys.add(key)
                loader.tile_state(key, "fail" if key in streamer.bad else "done")
                if key not in streamer.bad and len(done_keys) % 3 == 0:
                    loader.pulses.append(((key[0] + 0.5) * S, (key[1] + 0.5) * S, (110, 235, 255), time.monotonic(), 14.0, 0.7))
                progressed = True
        if progressed:
            loader.tick(len(done_keys) / total_chunks, f"chunk {len(done_keys)}/{len(first)}")
        else:
            loader.draw()
    keep_window_alive(False)
    gc.freeze()                                    # the world is ~half a million long-lived objects: a full collection of them froze the game for ~0.4 s
    gc.enable()
    if a.test or a.nomenu:
        loader.tick(len(first) / total_chunks, "Подготовка на сообраќајот")
        load_while_drawing(start_workers)
        if sim.tproc is not None:
            sim.tproc.starting = False
            if not sim.tproc.wait_ready(draw=loader.draw):
                sim.tproc = None                   # the worker failed: traffic runs in this process as before
    loader.finish()
    if vsync:
        rl.set_window_state(rl.FLAG_VSYNC_HINT)
    rl.set_target_fps(0 if a.test else 144)
    gc.freeze()
    gc.set_threshold(50000, 10, 10)                # avoid gen0/gen1 micro-pauses on per-frame tuples/lists
    fastrl.hold(False)
    sys.setswitchinterval(0.001)                   # a background thread keeps the interpreter lock from the frame 1 ms at a time, not 5
    res_ = a.sandbox or ""
    restart_menu = None
    if a.window_pos:
        try:
            rl.set_window_position(*(int(v) for v in a.window_pos.split(",")))
        except Exception:  # noqa: BLE001
            pass
    mpg = None                                             # multiplayer sync (mpgame.Game) when a lobby game was started
    workers = threading.Thread(target=start_workers, daemon=True)
    if not a.test and not a.nomenu:                # their worlds load while the title menu is up
        workers.start()
    log("[game] ready")
    if not aud.muted:
        spk.go.set()
    if world._hedge is not None and not world.road_surface_tiles:  # baked cities only need sparse fallback cells
        threading.Thread(target=world._hgrid.warm, args=(*world.spawn[:2], threading.Event()), daemon=True).start()
    if a.nomenu and loader.music is not None:
        loader.music.close()
    if not a.test and not a.nomenu:
        if a.load_slot and savegame.read(a.load_slot):
            pre = f"load{a.load_slot}"
        res_ = pre if pre not in ("", "rebuild") else menu_mod.run(cfg, apply_cfg, False, aud=aud, music=loader.music, chase_music=chase_music)
        if loader.music is not None:
            loader.music.close()
        workers.join()                                     # leaving while the workers are being started would hang
        if res_ == "quit":
            rl.close_window()
            return
        if res_ == "rebuild":                                          # confirmed in the menu: start again and build
            import updater
            if "--rebuild" not in sys.argv:
                sys.argv.append("--rebuild")
            updater.restart()
            rl.close_window()
            return
        apply_cfg(cfg, True)
        characters.apply(sim, cfg["lik"])
        sim.clock.hour = cfg["hour"] % 24.0
        _ms = menu_mod.MP.get("session")
        if _ms is not None and _ms.state == "playing":
            import atexit
            import mpgame
            if sim.tproc is not None:              # multiplayer moves cars between PCs: traffic stays in this process
                sim.tproc.stop()
                sim.tproc = None
            mpg = mpgame.Game(sim, _ms)
            mpgame.spawn(sim, world, _ms)
            atexit.register(_ms.leave)
        if res_.startswith("load"):
            d_ = savegame.read(int(res_[4:]))
            if d_:
                sx, sy = savegame.restore(sim, cfg, d_, int(res_[4:]))
                apply_cfg(cfg, True)
    elif a.mp_host or a.mp_join:                           # developer: no menus, straight into a multiplayer room
        _ms = _auto_mp(a)
        if a.hero >= 0:
            cfg["lik"] = a.hero
        apply_cfg(cfg, True)
        characters.apply(sim, cfg["lik"])
        sim.clock.hour = cfg["hour"] % 24.0
        if _ms is not None and _ms.state == "playing":
            import atexit
            import mpgame
            if sim.tproc is not None:
                sim.tproc.stop()
                sim.tproc = None
            mpg = mpgame.Game(sim, _ms)
            mpgame.spawn(sim, world, _ms)
            atexit.register(_ms.leave)
    if (a.walker or (not a.test and not a.car)) and not a.foot and sim.mode == "car" and not res_.startswith("load"):
        sim.exit_car()
        if mpg is None and not a.start and world.walk_spawn:
            wk_ = sim.walker
            wk_.x, wk_.y, wk_.h = sim.safe = world.walk_spawn
            wk_.lx, wk_.ly = sx, sy = wk_.x, wk_.y
            wk_.az = sim.safe_z = world.ground_y(sx, sy)
    if mpg is None:
        origin = (world.walk_spawn or world.spawn)[:2]
        sim.kit = fieldgear.Kit(fieldgear.sites(world, origin), sim.kit.owned)
    else:
        sim.kit = None
    hud.set_banner(rng.choice(slang.START), 4.0)
    popups.add(rng.choice(slang.TIPS), sx, sy, 6.0, 7.0, (200, 230, 255), 20)

    cam_x, cam_y, ppm = sx, sy, 9.0
    cam_vx, cam_vy = 0.0, 0.0
    cam_tx = cam_ty = None
    cam_h = world.ground_y(sx, sy)
    dt_smooth = None
    user_zoom = a.zoom
    if a.test and os.environ.get("SK242_TEST_CHASE"):          # test harness: street-level chase camera (3D placement checks)
        cfg["debug_chase"] = True
    view_mode = cockpit_mod.CHASE if cfg["debug_chase"] else cockpit_mod.TOP
    test_cockpit = os.environ.get("SK242_TEST_COCKPIT", "") if a.test else ""
    if test_cockpit:
        kind_, sep_, look_ = test_cockpit.partition(":")
        kind_ = int(kind_) if kind_.isdigit() else cockpit_mod.YUGO
        test_cockpit = look_ if sep_ and look_ else test_cockpit
        if kind_ not in cockpit_mod.INTERIORS:
            raise ValueError(f"No cockpit art for vehicle {kind_}")
        car_ = actors.Body(sim.car.x, sim.car.y, sim.car.h, kind_, sim.car.color)
        sim.bodies.remove(sim.car)
        sim.bodies.append(car_)
        sim._board(car_)
        view_mode = cockpit_mod.INSIDE
    show_map = False
    mouse_grab = False
    mouse_steer = 0.0
    show_dbg = a.test > 0 and not test_cockpit
    perf_capture = bool(a.test and os.environ.get("SK242_PERF_KEEP_MODE"))
    adaptive = not a.test or (perf_capture and os.environ.get("SK242_PERF_ADAPTIVE") == "1")
    shake = 0.0
    frame = 0
    t_game = 0.0
    wx = weather_mod.Weather()
    if a.weather:
        wx_mode_cli = {"clear": 0, "cycle": 1, "rain": 2}[a.weather]
        cfg["weather"] = wx_mode_cli
        wx.reset(wx_mode_cli)
    elif cfg.get("weather", 1) == 2:
        wx.reset(2)
    ft_hist = []
    frame_ms = []
    fps_acc = {"t": time.perf_counter(), "n": 0, "ms": {}, "cm": time.thread_time(), "cp": time.process_time(), "cpus": set()}
    hitch_t0, hitch_n = time.perf_counter(), 0          # frames over 100 ms are written to logs/game.log with what took the time
    gc_t = [0.0, 0.0]

    def gc_cb(phase, info):
        if phase == "start":
            gc_t[0] = time.perf_counter()
        else:
            gc_t[1] += time.perf_counter() - gc_t[0]
    gc.callbacks.append(gc_cb)
    auto_q = 1.0
    vs_on, vs_t = True, 0.0                              # adaptive vsync state
    last_crash_txt = 0.0
    tip_t = 25.0
    mission_tip_t = 10.0                                   # first freeroam mission-arrow tooltip 10 s after start
    want_menu = False
    encounter_menu = None
    convo_click = None
    convo_due = 0.0

    def hero_who():
        return characters.LIKOVI[getattr(sim, "lik", 0) % len(characters.LIKOVI)][1]

    def _roll_hero_line():
        hero = characters.LIKOVI[getattr(sim, "lik", 0) % len(characters.LIKOVI)][0]
        lang = getattr(sim, "lang", 1)
        if rng.random() < 0.3:
            return rng.choice(street_speech.HERO[0 if hero in ("mali", "palavko", "srednoskolec") else lang])
        lines = hero_lines.LINES.get(hero)
        return rng.choice(talk.pool(lines, lang)) if lines else None

    _hero_q = []

    def _refill_hero_q():
        if aud.muted or cfg["vol_master"] <= 0.0 or cfg["vol_speech"] <= 0.0:
            return
        hw_ = hero_who()
        lang_ = getattr(sim, "lang", 1)
        while len(_hero_q) < 2:
            ln_ = _roll_hero_line() or rng.choice((TXT("main.0021"), TXT("main.0022"), TXT("main.0023")))
            _hero_q.append((hw_, lang_, ln_))
            spk.prefetch(ln_, hw_)

    def hero_line():
        hw_ = hero_who()
        lang_ = getattr(sim, "lang", 1)
        while _hero_q:
            q_who, q_lang, q_ln = _hero_q.pop(0)
            if q_who == hw_ and q_lang == lang_:
                _refill_hero_q()
                return q_ln
        _refill_hero_q()
        return _roll_hero_line()

    _refill_hero_q()
    worst_bake = 0.0

    def npc_callouts_suppressed():
        return (
            t_game < pois.sup_until
            or t_game < say_state["sup_until"]
            or encounter_menu is not None
            or (say_state["prio"] and (aud.speaking() or bool(pend_say)))
            or (sim.missions.enabled and sim.missions.callout_target(sim.focus()[:2]) is not None)
        )

    def say(text, x, y, who=None, prio=False, cop=False, heli=False):
        """Speak a line (Macedonian formant synth, background thread). Volume falls off with distance.
        cop: a police shout in a chase: carries twice as far, cuts in on whatever is being said and is not muffled in the car."""
        if aud.muted or cfg["vol_master"] <= 0.0 or cfg["vol_speech"] <= 0.0:
            return
        fx_, fy_, _, _ = sim.focus()
        vol = 1.0 if prio else max(0.0, 1.0 - math.hypot(x - fx_, y - fy_) / (120.0 if heli else 70.0 if cop else 32.0))
        gain_ = 4.4 if heli else 3.4 if cop else 1.0           # the police are loud: louder than everybody else, the helicopter's loudhailer most of all
        if cop:
            prio = True
        if vol < 0.15 or len(text) > 90:
            return
        if not prio and (monuments.line or monuments.queue or npc_callouts_suppressed()):
            return                                              # hero / encounter / conversation speech suppresses other NPC callouts
        for k_ in [k_ for k_, v_ in pend_say.items() if t_game - v_[2] > 4.0]:   # lost requests never block speech
            del pend_say[k_]
        if not prio and (t_game - say_state["t"] < 1.3 or aud.speaking() or pend_say):
            return                                              # one voice at a time
        say_state["t"] = t_game
        say_state["prio"] = prio
        key = (text, who or "")
        if prio:
            pend_say.clear()
            spk.flush()
            aud.stop_speech()
        pend_say[key] = (vol, prio, t_game, gain_)
        spk.request(key, text, who or "", prio=prio)

    def handle_events():
        nonlocal shake, last_crash_txt
        particles.jets.clear()
        fxs, fys, _a, _b = sim.focus()
        wd_ = getattr(sim, "wanted", None)
        chase_ = wd_ is not None and wd_.active and wd_.level > 0
        for kind_, d_ in sim.events:
            if kind_ == "shout_self":
                say_state["sup_until"] = max(say_state["sup_until"], t_game + 4.0)
            elif kind_ == "shout" and (d_.get("encounter") or d_.get("convo") or d_.get("mission")):
                say_state["sup_until"] = max(say_state["sup_until"], t_game + 5.0)

        def near(x, y, r=60.0):
            return math.hypot(x - fxs, y - fys) < r
        for kind, d in sim.events:
            if kind == "punch" or kind == "kick":
                aud.at(kind if d["hit"] else "swing", d["x"], d["y"], 1.0 if d["hit"] else 0.5, ref=14.0)
                if d["hit"]:
                    particles.sparks(d["x"], d["y"], 5, 1.1)
                    shake = max(shake, 0.25)
            elif kind == "mp_closed":
                hud.set_banner(d["why"] or "Врската се прекина", 6.0)
            elif kind == "dog_bark":
                aud.at("bark_" + "abcd"[d["voice"]], d["x"], d["y"], 1.0, d["pitch"], maxd=110.0, ref=16.0)
                if d.get("text") and near(d["x"], d["y"], 30.0):
                    popups.add(d["text"], d["x"], d["y"], 1.4, 1.2, (255, 235, 200), 18)
            elif kind == "bird_call":
                aud.at(d["call"], d["x"], d["y"], 0.7, 1.0, maxd=70.0, ref=8.0)
            elif kind == "dog_yip":
                aud.at("yip", d["x"], d["y"], 0.9, d["pitch"], maxd=80.0, ref=12.0)
            elif kind == "dog_pet":
                aud.at("yip", d["x"], d["y"], 0.7, d["pitch"] * 0.8, maxd=50.0, ref=10.0)
                particles.emit("b", d["x"], d["y"], 0.9, 0, 0, 1.4, 6, 0.16, 1.1, (255, 120, 160), 1.0, 0.8, 0.0)
            elif kind == "hit":
                particles.emit("b", d["x"], d["y"], 1.0, 0, 0, 1.5, 4, 0.18, 0.5, (190, 20, 24), 2.0, 0.8, -6.0)
            elif kind == "ko":
                aud.play("body_fall", 0.8, 0.7)
                popups.add(TXT("main.0004"), d["x"], d["y"], 2.6, 1.8, (255, 230, 90), 26)
            elif kind == "gunfire":
                aud.at({"zolja": "rocket_launch", "pistol": "shot_pistol", "uzi": "shot_uzi", "shotgun": "shot_shotgun", "kalash": "shot_kalash", "revolver": "shot_pistol", "smg": "shot_uzi", "btr": "shot_shotgun"}.get(d["kind"], "shot")
                       if near(d["x"], d["y"], 70.0) else "shot_distant",
                       d["x"], d["y"], 0.9 if d["kind"] == "zolja" else 1.0, {"uzi": 1.25, "kalash": 0.9, "shotgun": 0.7, "btr": 0.55}.get(d["kind"], 1.0), maxd=260.0, ref=16.0)
            elif kind == "bullet_wall":                              # chips of plaster + dust puff
                aud.at("bullet_ricochet" if rng.random() < 0.4 else "bullet_wall", d["x"], d["y"], 0.85, ref=12.0)
                particles.debris(d["x"], d["y"], (200, 194, 180), 4, 1.2)
                particles.smoke(d["x"] + d["nx"] * 0.3, d["y"] + d["ny"] * 0.3, 0.0, 1, 1.2, d["nx"] * 2, d["ny"] * 2, 0.4)
            elif kind == "bullet_car":
                aud.at("bullet_car_ping", d["x"], d["y"], 0.5)                               # metal: sparks
                particles.sparks(d["x"], d["y"], 6, 0.9)
            elif kind == "bullet_tree":
                aud.at("bullet_tree", d["x"], d["y"], 0.4)
                particles.leaves(d["x"], d["y"], 5)
            elif kind == "bullet_ground":
                aud.at("bullet_ground", d["x"], d["y"], 0.35)
                particles.smoke(d["x"], d["y"], 0.1, 1, 0.2, 0, 0, 0.35)
                particles.debris(d["x"], d["y"], (120, 112, 100), 3, 0.2)
            elif kind == "rocket_trail":
                if rng.random() < 0.7:
                    particles.smoke(d["x"], d["y"], 0.3, 1, 1.1, 0, 0, 0.5)
            elif kind == "weapons_new":
                hud.set_banner(TXT("main.0005"), 4.0)
            elif kind == "pay":
                gains.add(d["amount"], d["x"], d["y"])
                aud.play("cash", 0.35, 1.0 + min(0.5, d["amount"] / 80.0))
            elif kind == "wish_throw":
                gains.add(-d["amount"], d["x"], d["y"])
                aud.play("tick", 0.4, 1.3)
            elif kind == "wish":                                     # the coin reaches the water (wishes.py)
                aud.at("splash", d["x"], d["y"], 0.22, 1.5)
                w_ = int(210 - 105 * sim.clock.dark)
                particles.emit("r", d["x"], d["y"], 0.0, 0, 0, 0, 1, 0.08, 0.7, (w_, w_, w_), 0, 1.6, base=d["h"])
                particles.emit("j", d["x"], d["y"], 0.02, 0, 0, 1.4, 6, 0.02, 0.35, (w_, w_, w_), 0.5, 0, -9.81, base=d["h"])
                hud.set_banner(d["text"], 3.0)
            elif kind == "wish_broke":
                aud.play("denied_buzz", 0.4)
                hud.set_banner(d["text"], 2.0)
            elif kind == "fine":                                     # you broke something (Sim.fine)
                if d["amount"]:
                    gains.add(-d["amount"], d["x"], d["y"])
                if t_game > sx.get("fine", 0.0):
                    sx["fine"] = t_game + 20.0
                    aud.play("denied_buzz", 0.4)
                    hud.set_banner(rng.choice(("Лош граѓанин! Скршеното се плаќа.", "Лоша карма: што ќе скршиш, ќе платиш.", "Градот не ти е играчка. Плаќај!")), 2.5)
            elif kind == "board":
                aud.play("bus_air_brake", 0.5)
                aud.play("bus_door", 0.6)
                if d.get("train"):
                    hud.set_banner(trains.TXT_BOARD + f"{d['fare']}" + trains.TXT_BOARD2, 5.0)
                    continue
                hud.set_banner((TXT("main.0006") + f"{d['fare']}" + TXT("main.0007")), 5.0)
            elif kind == "alight":
                aud.play("bus_door", 0.6)
                hud.set_banner(trains.TXT_ALIGHT if d.get("train") else TXT("main.0008"), 2.0)
            elif kind == "bleed":
                streamer.add_decal(("d", d["x"], d["y"], rng.uniform(0.25, 0.5), (150, 20, 24, 190)))
            elif kind == "ped_shot":
                aud.at("bullet_flesh", d["x"], d["y"], 1.0, ref=12.0)
                streamer.add_decal(("d", d["x"], d["y"], 0.8, (150, 20, 24, 200)))
            elif kind == "shot":
                aud.play("shot", 1.0, 1.0)
                n = int(math.hypot(d["x1"] - d["x0"], d["y1"] - d["y0"]) / 1.5) + 1
                for i in range(n):
                    f = i / n
                    particles.emit("k", d["x0"] + (d["x1"] - d["x0"]) * f, d["y0"] + (d["y1"] - d["y0"]) * f, 1.0, 0, 0, 0, 1, 0.12, 0.12, (255, 240, 160), 0.1, 0.5, 0.0)
                particles.sparks(d["x1"], d["y1"], 6, 1.0)
                shake = max(shake, 0.3)
            elif kind == "hurt" or kind == "hurt_car":
                aud.play("hurt_thud", 0.9, 0.85)
                shake = max(shake, 0.5)
            elif kind == "knocked_out":
                hud.set_banner(rng.choice(slang.KO_SELF), 3.5)
                if d["lost"]:
                    popups.add((f"-{d['lost']}" + TXT("main.0009")), sim.walker.x, sim.walker.y, 3.0, 3.0, (255, 150, 140), 22)
            elif kind == "wake":
                hud.set_banner(TXT("main.0010"), 2.5)
            elif kind == "bought":
                aud.play("eat", 0.8)
                popups.add((f"{d['item']}  +{d['heal']}" + TXT("main.0011")), sim.walker.x, sim.walker.y, 2.8, 2.4, (255, 220, 120), 22)
                hud.set_banner(rng.choice(slang.BOUGHT), 2.0)
            elif kind == "rent":
                aud.play("cash", 0.35, 1.0)
                popups.add((f"{d['item']}  -{d['price']}" + TXT("main.0012")), sim.walker.x, sim.walker.y, 2.8, 2.0, (255, 220, 120), 20)
            elif kind == "broke":
                aud.play("denied_buzz", 0.6)
                popups.add((f"{d['item']} = {d['price']}" + TXT("main.0012")), sim.walker.x, sim.walker.y, 2.8, 2.0, (255, 150, 140), 20)
                hud.set_banner(rng.choice(slang.BROKE), 2.0)
            elif kind == "cash":
                aud.play("cash", 0.8)
                popups.add((f"+{d['amt']}" + TXT("main.0013")), d["x"], d["y"], 2.0, 1.8, (140, 255, 150), 22)
            elif kind == "gun":
                aud.play("weapon_pickup", 0.8, 1.4)
                aud.play("gun_jingle", 0.7)
                hud.set_banner((d.get('name', TXT("main.0055")).upper() + TXT("main.0014")), 2.4)
            elif kind == "fuel":
                aud.play("fuel_pour", 0.6, 0.9)
                hud.set_banner((TXT("main.0015") + f"{int(d['f'] * 100)}%."), 2.0)
            elif kind == "station":                                  # petrol station / car wash service (stations.py)
                aud.play(d.get("snd", "cash"), 0.6, 0.9)
                hud.set_banner(d["text"], 3.0)
            elif kind == "heli_board":                               # each time you get in: how to fly it (also on the left while flying)
                hud.set_banner("Почекај роторот, Space искачи, Shift спушти, W/S напред, A/D сврти", 6.0)
            elif kind == "compound_warn":                            # police stations / barracks (compounds.py); not in text/ yet
                hud.set_banner(d["text"], 3.5)
                aud.play("whistle_ref" if d["kind"] == "police" else "denied_buzz", 0.7)
            elif kind == "compound_alarm":
                text = "Неовластен влез!" if d["kind"] == "public" else "Уапси го!" if d["kind"] == "police" else "Тревога! Војската пука!"
                hud.set_banner(text, 2.5)
            elif kind == "wanted_up":                                   # stars rose (wanted.py)
                hud.set_banner(d["text"], 3.0)
                aud.play("whistle_ref", 0.7, 1.1)
            elif kind == "wanted_seen":
                hud.set_banner(d["text"], 2.0)
            elif kind == "wanted_lost":
                hud.set_banner(d["text"], 3.0)
            elif kind == "wanted_clear":
                if d.get("reason") in ("busted", "wasted"):
                    chase_music.fade_out(3.5)
                if d["text"]:
                    hud.set_banner(d["text"], 3.0)
                aud.play("weapon_pickup", 0.5, 1.4)
            elif kind == "cuffs":
                aud.play("weapon_pickup", 0.7, 0.6)
            elif kind == "busted":
                chase_music.fade_out(3.5)
                aud.play("body_fall", 0.5, 1.2)
                hud.banner = ("", 0.0)                                  # the "Стој!" warning would sit over УАПСЕН
                if d["lost"] and sim.walker is not None:
                    popups.add(f"-{d['lost']} ден.", sim.walker.x, sim.walker.y, 3.0, 3.0, (255, 150, 140), 22)
            elif kind == "fence_cut":                                   # Макази: a quiet snip, a few sparks off the wire
                aud.play("weapon_pickup", 0.35, 1.6)
                particles.sparks(d["x"], d["y"], 3, 0.6)
                hud.set_banner("Оградата е пресечена", 1.2)
            elif kind == "fence_down":
                aud.play("hurt_thud", 0.9, 0.6)
                particles.sparks(d["x"], d["y"], 10, 1.0)
            elif kind == "barbed":
                aud.play("hurt_thud", 0.6, 1.3)
                particles.emit("b", d["x"], d["y"], 1.0, 0, 0, 1.2, 3, 0.12, 0.4, (190, 20, 24), 1.5, 0.8, -6.0) if not d.get("car") else particles.sparks(d["x"], d["y"], 4, 0.8)
                hud.set_banner("Бодликава жица!", 1.2)
            elif kind == "passenger_board":
                armed = sim.weapon in actors.WEAPONS and sim.weapon not in actors.MELEE and sim.weapon != "zolja"
                hud.set_banner("Сопатник: нишани со глувчето и пукај со лев клик" if armed else "Сопатник: за пукање влези со огнено оружје", 3.0)
            elif kind == "btr_board":
                hud.set_banner("БТР-80: Ctrl пука (30 мм), Shift + A/D ја врти купола", 6.0)
            elif kind == "btr_empty":
                hud.set_banner("Нема повеќе муниција за топот", 2.5)
            elif kind == "shell_hit":                                # 30 mm: sparks, chips, a puff, a crack
                particles.sparks(d["x"], d["y"], 18, 1.2)
                particles.debris(d["x"], d["y"], (170, 160, 140), 8, 0.8)
                particles.smoke(d["x"], d["y"], 0.5, 2, 1.0, 0, 0, 0.8)
                aud.at("bullet_car_ping" if rng.random() < 0.5 else "bullet_wall", d["x"], d["y"], 0.8, 0.7)
                if near(d["x"], d["y"], 40.0):
                    shake = max(shake, 0.35)
            elif kind == "muzzle":
                particles.sparks(d["x"], d["y"], 5, 2.3)
                if "ex" in d:                                    # БТР: a spent 30 mm case out of the ejection port, barrel-wide brass
                    ca_ = d["ea"] - math.pi / 2
                    particles.emit("d", d["ex"], d["ey"], d["ez"], math.cos(ca_) * 3.5, math.sin(ca_) * 3.5, 2.5, 1, 0.2, 6.0, (240, 196, 90), 0.4, 0.0, -9.0)
                shake = max(shake, 0.2)
            elif kind == "heli_land":                                # F in mid-air: not in text/ yet (hand-edited folder)
                hud.set_banner("Прво слетај, па излези!", 2.5)
            elif kind == "fuel_low":
                aud.play("fuel_warning", 0.6, 0.9)
                hud.set_banner(TXT("main.0016"), 3.0)
            elif kind == "fuel_out":
                if sim.car is not None and sim.car.kind not in vehicles.FLY and vehicles.ENGINE_SOUND[sim.car.kind] not in ("engine_ev", "engine_cycle"):
                    aud.play("engine_stall", 0.8)
                hud.set_banner(TXT("main.0017"), 3.5)
            elif kind == "teleport":
                aud.play("teleport_whoosh", 0.5, 0.7)
            elif kind == "gsfx":                                     # garbage trucks and containers (garbage.py)
                aud.at(d["name"], d["x"], d["y"], d["vol"], 1.0, maxd=60.0, ref=7.0)
            elif kind == "stink":
                particles.stink(d["x"], d["y"], d["z"], d["n"])
            elif kind == "litter_spill":                             # a litter bin was knocked over (its rubbish: LitterBins.trash)
                aud.at("crash_metal", d["x"], d["y"], 0.35, 1.5)
            elif kind == "garbage_dump":                             # the bin is emptied into the hopper: litter and a burst of stink
                particles.debris(d["x"], d["y"], (120, 110, 90), 8, d["z"])
                particles.emit("g", d["x"], d["y"], d["z"], 0, 0, 0.9, 6, 0.9, 2.4, (160, 175, 40), 1.2, 3.0)
            elif kind == "spray":
                base = world.ground_y(d["x0"], d["y0"])
                particles.jet((d["x0"], base+1.3, d["y0"]), (d["x1"], base+.8, d["y1"]), t_game, dt, sim.clock.dark)
            elif kind == "extinguished":
                aud.at("fire_out_hiss", d["x"], d["y"], 0.7)
                particles.smoke(d["x"], d["y"], 0.0, 6, 0.8, 0, 0, 1.6)
                popups.add(TXT("main.0018"), d["x"], d["y"], 3.0, 3.0, (170, 220, 255), 22)
            elif kind in ("revived", "revived_ped"):
                aud.play("revive", 0.9)
                aud.play("defib_zap", 0.6)
                if kind == "revived":
                    hud.set_banner(TXT("main.0019"), 3.0)
                else:
                    popups.add(TXT("main.0020"), d["x"], d["y"], 2.4, 2.0, (170, 255, 190), 24)
            if kind == "crash":
                if d["impact"] > 8:
                    aud.at("crash_glass", d["x"], d["y"], 0.6)
                aud.at("crash" if d["impact"] > 6 else "crash_light", d["x"], d["y"], min(1.0, d["impact"] / 14.0), 1.0 + rng.uniform(-0.1, 0.1))
            elif kind == "horn":
                k_ = d["body"].kind
                aud.horn(vehicles.HORN_SOUND[k_], d["body"].x, d["body"].y, (1.0 + (k_ % 3) * 0.04) * vehicles.sound_pitch(k_))
            elif kind == "explode":
                if near(d["body"].x, d["body"].y, 90):
                    aud.at("crowd_panic", d["body"].x, d["body"].y, 0.5, 1.0, "ambient", 140.0, 20.0)
                aud.at("boom" if near(d["body"].x, d["body"].y, 150) else "boom_distant", d["body"].x, d["body"].y, 1.0, maxd=450.0, ref=40.0)
            elif kind == "splash":
                aud.at("splash_big" if d.get("big") else "splash", d["x"], d["y"], 0.8 if not d.get("big") else 1.0, 0.8 if d.get("big") else 1.0)
            elif kind == "hurt_fall":
                aud.play("body_fall", 0.45, 1.5)
            elif kind == "fall":
                aud.at("crash", d["x"], d["y"], min(1.0, d["speed"] / 14.0), 0.8)
            elif kind in ("burek", "ajvar"):
                aud.play("eat" if kind == "burek" else "chime", 0.7)
            elif kind == "ped_hit":
                aud.at("body_hit_car", d["ped"].x, d["ped"].y, 0.6, 0.6)
            if kind == "shout":
                rb_ = getattr(sim, "riding", None)
                if d.get("encounter") or d.get("convo") or d.get("mission"):
                    say(d["text"], d["x"], d["y"], d.get("who"), prio=True)
                elif npc_callouts_suppressed():
                    d["muted"] = True
                elif rb_ is not None and d.get("who") == TXT("transit.0008") and math.hypot(d["x"] - fxs, d["y"] - fys) < 25:
                    car_radio.duck(3.5)                  # your bus calls out the stop: the radio drops to 25 % first
                    say(d["text"], fxs, fys, d.get("who"), True)
                elif d.get("cop") or not chase_ or rng.random() < 0.12:
                    say(d["text"], d["x"], d["y"], d.get("who"), cop=bool(d.get("cop")), heli=bool(d.get("heli")))
                    if d.get("cop"):
                        cop_glows.append([d["x"], d["y"], t_game])         # the blue edge glow towards whoever is shouting at you
                else:
                    d["muted"] = True                    # being chased: the other NPCs fall (almost) silent so the cops' shouts come through
            elif kind == "shout_self":
                ln_ = hero_line() or rng.choice((TXT("main.0021"), TXT("main.0022"), TXT("main.0023")))
                d["text"] = ln_
                say(ln_, fxs, fys, hero_who(), True)
        for kind, d in sim.events:
            if kind == "crash":
                b, imp = d["body"], d["impact"]
                if imp > 2.5:
                    particles.sparks(d["x"], d["y"], int(min(14, imp * 1.4)))
                if imp > 6:
                    c = gl3d.paint_scheme(b.kind, b.color)[0]
                    particles.debris(d["x"], d["y"], c, int(min(10, imp)))
                if b.player_car and sim.mode == "car":
                    shake = max(shake, min(imp * (0.26 if b.kind in vehicles.FLY else 0.12), 3.2))
                if d["kind"] == "tree_shed":                       # first hit: dramatic shockwave burst of 3D tumbling leaves & twigs
                    streamer.tree_changed(d["x"], d["y"])
                    sh_ = getattr(world, "shedding", {}).get((d["x"], d["y"]))
                    sp_ = sh_[2] if sh_ else None
                    particles.leaf_burst(d["x"], d["y"], world.tree_leaf_col(d["x"], d["y"]), 38, 4.6, 1.4, (2.2, 7.5), (-1.4, 2.6), species=sp_)
                    aud.at("tree_break", d["x"], d["y"], 0.3, 1.3)
                if d["kind"] in ("break", "break_tree"):           # knocked it over: hide the mesh, throw bits
                    (streamer.tree_changed if d["kind"] == "break_tree" else streamer.reload_near)(d["x"], d["y"])
                    particles.debris(d["x"], d["y"], (120, 96, 70) if d["kind"] == "break_tree" else (150, 150, 156), 12, 0.6)
                    if d["kind"] == "break_tree":
                        particles.leaves(d["x"], d["y"], 24)
                    aud.at("tree_break" if d["kind"] == "break_tree" else "crash_metal", d["x"], d["y"], min(0.6, 0.2 + imp / 20.0), 0.8)
                if d["kind"] == "bin" and imp > 1.5:                # a waste container: clang, it only dents
                    aud.at("crash_metal", d["x"], d["y"], min(0.5, 0.15 + imp / 24.0), 1.1)
                if d["kind"] == "tree" and imp > 2:
                    particles.leaves(d["x"], d["y"], int(min(14, imp * 2)))
                    if t_game - last_crash_txt > 2.5 and b.player_car:
                        popups.add(rng.choice(slang.TREE), b.x, b.y, 3.0, 2.0, (160, 255, 160))
                        last_crash_txt = t_game
                elif imp > 5 and t_game - last_crash_txt > 2.5 and b.player_car:
                    popups.add(rng.choice(slang.CRASH), b.x, b.y, 3.0, 2.0, (255, 210, 120))
                    last_crash_txt = t_game
            elif kind == "ped_hit":
                p, b = d["ped"], d["body"]
                streamer.add_decal(("d", p.x, p.y, 0.9, (150, 20, 24, 200)))
                streamer.add_decal(("d", p.x + 0.4, p.y - 0.3, 0.5, (130, 16, 20, 180)))
                particles.emit("b", p.x, p.y, 0.8, 0, 0, 2.2, 10, 0.26, 0.9, (190, 20, 24), 3.0, 0.8, -6.0)
                popups.add(rng.choice(slang.PED_HIT), p.x, p.y, 2.6, 2.2, (255, 160, 150))
                sim.stats["peds"] += 1
                if b.player_car:
                    shake = max(shake, 0.5)
            elif kind == "shout":
                if d.get("muted"):
                    continue
                spk_ = sim.walker if d.get("me") else next((p_ for p_ in sim.peds.list if abs(p_.x - d["x"]) < 0.01 and abs(p_.y - d["y"]) < 0.01), None)   # the bubble follows the speaker
                who_raw = d.get("who") or (hero_who() if d.get("me") else None)
                if d.get("mission"):
                    popups.add(d["text"], d["x"], d["y"], 2.7, 5.2, (255, 196, 240), 22, None, True, who=who_raw, role="mission")
                elif d.get("encounter") or d.get("convo"):
                    popups.add(d["text"], d["x"], d["y"], 2.7, 5.0, (255, 232, 150), 22, spk_, True, who=who_raw, role="encounter")
                elif d.get("cop"):                       # police callouts: pulsing siren card, visible off-screen too
                    popups.add(d["text"], d["x"], d["y"], 2.8, 4.4 if d.get("heli") else 3.6, (255, 226, 90), 24 if d.get("heli") else 22, spk_, True, who=who_raw, role="heli" if d.get("heli") else "cop")
                else:
                    is_bus = bool(who_raw and who_raw.split("#")[0] == TXT("transit.0008"))
                    popups.add(d["text"], d["x"], d["y"], d.get("height",2.4), 2.6, (255, 255, 255), 18, spk_, False, who=who_raw, role="hero" if d.get("me") else ("bus" if is_bus else "ped"))
            elif kind == "shout_self":
                if sim.walker and d.get("text"):
                    popups.add(d["text"], sim.walker.x, sim.walker.y, 2.4, 3.0, (160, 255, 200), 20, sim.walker, True, who=hero_who(), role="hero")
            elif kind == "horn":
                b = d["body"]
                popups.add(rng.choice(slang.HORN), b.x, b.y, 3.2, 1.4, (255, 240, 120), 24, b)
            elif kind == "burek":
                popups.add(rng.choice(slang.BUREK), d["x"], d["y"], 2.5, 2.2, (255, 220, 110), 22)
                particles.emit("c", d["x"], d["y"], 0.8, 0, 0, 3, 10, 0.25, 0.9, (255, 210, 90), 3.0, 0.9, -6)
            elif kind == "ajvar":
                popups.add(rng.choice(slang.AJVAR), d["x"], d["y"], 2.5, 2.4, (255, 120, 100), 22)
                particles.emit("c", d["x"], d["y"], 0.8, 0, 0, 3, 14, 0.25, 0.9, (220, 40, 30), 3.0, 0.9, -6)
                hud.set_banner(TXT("main.0024"), 2.0)
            elif kind == "splash":
                popups.add(rng.choice(slang.SPLASH), d["x"], d["y"], 3.0, 2.8, (160, 210, 255), 22)
                particles.water_entry(d["x"], d["y"], sim.clock.dark, d.get("big", False))
                hud.set_banner(TXT("main.0025"), 1.6)
            elif kind == "hurt_fall":
                popups.add(rng.choice((TXT("main.0026"), TXT("main.0027"), TXT("main.0028"), TXT("main.0029"))), sim.walker.x, sim.walker.y, 3.0, 1.8, (255, 160, 160), 22)
            elif kind == "fall":
                b = d["body"]
                particles.debris(b.x, b.y, (120, 120, 120), 10, 0.4)
                popups.add(TXT("main.0030"), b.x, b.y, 3.2, 2.2, (255, 220, 160), 22)
            elif kind == "kerb":                                     # clunk over the kerb
                if d["body"].player_car:
                    aud.at("kerb_bump", d["body"].x, d["body"].y, min(0.35, d["speed"] / 40.0), 1.6)
            elif kind == "rocket":
                particles.explosion(d["x"], d["y"])
                aud.at("boom_rocket", d["x"], d["y"], 1.0, maxd=450.0, ref=40.0)
                streamer.add_decal(("d", d["x"], d["y"], 3.6, (20, 18, 16, 190)))
                shake = max(shake, 3.0)
            elif kind == "swing":
                _w = d.get("weapon")
                _snd = ("knuckles_hit" if d["hit"] else "swing") if _w == "knuckles" else (("chain_hit" if d["hit"] else "chain_swing") if _w == "chain" else ("bat_hit" if d["hit"] else "swing"))
                aud.at(_snd, d["x"], d["y"], 0.9 if d["hit"] else 0.35, ref=14.0)
            elif kind == "prop_break":                              # a punched / blasted prop: hide its mesh, throw bits
                (streamer.tree_changed if d["kind"] == "tree" else streamer.reload_near)(d["x"], d["y"])
                big = d["kind"] in ("post", "tree")
                particles.debris(d["x"], d["y"], (120, 96, 70) if d["kind"] == "tree" else (150, 150, 156), 14 if big else 8, 0.6)
                if d["kind"] == "tree":
                    particles.leaves(d["x"], d["y"], 24)
                aud.at("tree_break" if d["kind"] == "tree" else ("crash_metal" if d["kind"] == "post" else "crash_wood"), d["x"], d["y"], 0.5, 1.3 if not big else 0.9)
            elif kind == "prop_thud":
                aud.at("prop_thud", d["x"], d["y"], 0.4, 0.7)
                if d.get("leaves"):
                    particles.leaves(d["x"], d["y"], 8)
            elif kind == "cpr":
                if t_game > sx["cpr"]:
                    sx["cpr"] = t_game + 3.0
                    aud.at("cpr_pump", d["x"], d["y"], 0.5)
                particles.emit("c", d["x"], d["y"], 1.2, 0, 0, 1.5, 1, 0.3, 0.9, (255, 110, 150), 2.0, 0.8, 0.6)
            elif kind == "defib":
                aud.at("defib_zap", d["x"], d["y"], 0.8)
            elif kind == "car_ignite":
                b = d["body"]
                aud.at("fire_ignite", b.x, b.y, 0.7)
                popups.add(rng.choice((TXT("main.0031"), TXT("main.0032"), TXT("main.0033"))), b.x, b.y, 3.0, 2.2, (255, 170, 90))
            elif kind == "explode":
                b = d["body"]
                particles.explosion(b.x, b.y, base=b.az)
                streamer.add_decal(("d", b.x, b.y, 4.2, (20, 18, 16, 190)))
                streamer.add_decal(("d", b.x, b.y, 2.4, (8, 8, 8, 200)))
                shake = max(shake, 2.6 if math.hypot(b.x - cam_x, b.y - cam_y) < 80 else 0.6)
                popups.add(rng.choice(slang.EXPLODE), b.x, b.y, 4.5, 3.0, (255, 190, 80), 26)
            elif kind == "stolen":
                b = d["body"]
                if rng.random() < 0.25:
                    aud.at("car_alarm", b.x, b.y, 0.6, 1.0, "sfx", 120.0, 12.0)
                popups.add(TXT("main.0034"), b.x, b.y, 3.4, 2.0, (255, 255, 120), 22)
            elif kind == "door" or kind == "door_shut":
                aud.at("car_door_open" if kind == "door" else "car_door_close", d["body"].x, d["body"].y, 0.5 if kind == "door" else 0.7, 0.6 if kind == "door" else 0.75)
            elif kind == "slam" or kind == "knock_off":
                aud.at("car_door_slam", d["x"], d["y"], 0.9, 0.8)
                particles.emit("c", d["x"], d["y"], 0.3, 0, 0, 1.2, 8, 0.3, 0.6, (150, 140, 120), 1.0, 0.6, 0.5)
            elif kind == "enter":
                b = d["body"]
                popups.add(b.name, b.x, b.y, 3.4, 1.8, (200, 240, 255), 20)
            elif kind == "walker_dead":
                sim.stats["deaths"] += 1
                hud.set_banner(rng.choice(slang.DEATH), 3.0)
                if sim.walker:
                    streamer.add_decal(("d", sim.walker.x, sim.walker.y, 1.0, (150, 20, 24, 200)))
            elif kind == "respawn":
                hud.set_banner(TXT("main.0035"), 2.0)
            elif kind == "free_model":
                pass                      # the renderer owns the model and frees it in _free_orphans (freeing here too = double free, heap crash)
        sim.events.clear()

    def effects(dt):
        """skid marks, tyre smoke, damage smoke and fire."""
        for b in sim.bodies:
            sp = b.speed
            fx_, fy_ = math.cos(b.h), math.sin(b.h)
            if sp > 3.0 and b.alive:
                vl = abs(-b.vx * fy_ + b.vy * fx_)
                slipping = vl > 2.3 or (b.braking and sp > 9.0) or (b.empty is False and b.slip > 2.3)
                if slipping:
                    off, wd = -vehicles.rear_axle_x(b.kind), vehicles.DIMS[b.kind][1] / 2 - 0.12
                    pts = [(b.x - fx_ * off - fy_ * s * wd * -1, b.y - fy_ * off + fx_ * s * wd * -1) for s in (-1, 1)]
                    if b.skid:
                        for (px, py), (qx, qy) in zip(b.skid, pts):
                            if (px - qx) ** 2 + (py - qy) ** 2 < 25:
                                streamer.add_decal(("l", px, py, qx, qy, 0.13, (8, 8, 10, 110)))
                    b.skid = pts
                    if b.tra is not None:                          # a semi's trailer wheels leave their own marks, at the trailer's axle group
                        th_ = b.trh if b.trh is not None else b.h
                        tx_, ty_ = math.cos(th_), math.sin(th_)
                        tw_ = vehicles.RIGS[b.kind].track + 0.05 if b.kind in vehicles.RIGS else 2.55 / 2 - 0.12
                        pts2 = [(b.tra[0] - ty_ * s * tw_ * -1, b.tra[1] + tx_ * s * tw_ * -1) for s in (-1, 1)]
                        if getattr(b, "skid2", None):
                            for (px, py), (qx, qy) in zip(b.skid2, pts2):
                                if (px - qx) ** 2 + (py - qy) ** 2 < 25:
                                    streamer.add_decal(("l", px, py, qx, qy, 0.13, (8, 8, 10, 110)))
                        b.skid2 = pts2
                    if vl > 3.5 and rng.random() < 0.6:
                        particles.smoke(pts[0][0], pts[0][1], 0.0, 1, 0.3)
                else:
                    b.skid = b.skid2 = None
            else:
                b.skid = b.skid2 = None
            if b.exploded or b.health <= 0:
                particles.burning(b, dt)
            elif b.health < 35 and particles.rng.random() < 7 * dt:
                particles.smoke(b.x + fx_ * 1.4, b.y + fy_ * 1.4, 0.3 + (35 - b.health) / 50, 1, 1.0, base=b.az)

    def exhaust(dt):
        dt *= cfg.get("pollution", 1.0)
        if dt <= 0:
            return
        fxs, fys = sim.focus()[:2]
        for b in sim.bodies:
            if (b.x - fxs) ** 2 + (b.y - fys) ** 2 < 90 ** 2:
                particles.tailpipe(b, dt)
        for c in sim.traffic.cars:
            if (c.x - fxs) ** 2 + (c.y - fys) ** 2 < 70 ** 2:
                particles.tailpipe(c, dt, traffic=True)

    def spray(dt, cam_x, cam_y):
        if sim.car is not None:
            particles.wheel_spray(sim.car, dt, wx.wetness, sim.clock.dark, True)
        # Reserve space for player effects and blasts even on low detail.
        budget = min(240, particles.max * .65)
        if wx.rain > .02 and len(particles.p) < budget:
            r = particles.rng
            for _ in range(int(dt * 160 * wx.rain + r.random())):
                x, z = cam_x + r.uniform(-7, 7), cam_y + r.uniform(-7, 7)
                if world.surface(x, z) == 3 and weather_mod.puddle_at(x, z, wx.wetness) > .45:
                    particles.rain_hit(x, z, sim.clock.dark)
        for c in sim.traffic.cars:
            if len(particles.p) >= budget:
                break
            if abs(c.x - cam_x) < 55.0 and abs(c.y - cam_y) < 55.0:
                particles.wheel_spray(c, dt, wx.wetness, sim.clock.dark, False)

    def handle_places(fx_, fy_):
        r = places.update(fx_, fy_)
        first_call = not t_places["seen"]
        t_places["seen"] = True
        if r and not first_call:                            # the starting neighbourhood is not called out
            hud.set_place(r[0], r[1], 5.0)
            say(places.cur, fx_, fy_, TXT("main.0036"), True)      # spoken: just the name, the line stays on screen

    t_places = {"seen": False}
    amb_state = {"next": 8.0, "dens": 0.3}

    def density_at(x, y):
        """0 (open land) .. 1 (dense old-town blocks): buildings in this and the neighbouring chunks."""
        S_ = world.chunk
        cx, cy = int(x // S_), int(y // S_)
        n = 0
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                ch = world.chunks.get((cx + dx, cy + dy))
                if ch:
                    n += len(ch["b"])
        return max(0.0, min(1.0, n / 450.0))

    sx = {"env": {}, "chk": 0.0, "next": 6.0, "pass": {}, "wnext": 3.0, "swim": 0.0, "hour": -1, "place": "", "h0": None, "cpr": 0.0}
    # (weight, key, where it comes from): `where` picks a spot of that biome near the listener
    def wildlife(fx_, fy_, dn, dk):
        e, h = sx["env"], sim.clock.hour
        night, dawn = dk > 0.6, 4.5 <= h < 8.0
        wat, tre, par = min(1.0, e.get("water", 0) * 4), min(1.0, e.get("tree", 0) * 3), min(1.0, (e.get("park", 0) + e.get("tree", 0)) * 2)
        town, open_ = dn, 1.0 - dn
        if night:
            o = [(1.5 * tre, "bird_owl", "tree"), (0.8 * tre, "bird_owl_little", "tree"), (1.2 * par, "bird_nightingale", "park"), (1.5 * wat, "frog_croak", "water"),
                 (0.6 * town, "dog_pack_distant", None), (0.5 * town, "cat_fight", None), (0.6 * town, "cat_meow", None), (0.4, "dog_howl", None),
                 (0.3 * town, "tv_apartment", None), (0.3 * town, "window_open", None), (0.3 * town, "door_slam", None), (0.2 * town, "rat_squeak", None),
                 (0.15, "fireworks_distant", None), (0.15 * open_, "wind_gust", None)]
        else:
            o = [(2.5 * wat, "bird_duck_flock", "water"), (2.0 * wat, "bird_duck", "water"), (0.8 * wat, "bird_goose", "water"), (0.5 * wat, "bird_heron", "water"),
                 (0.7 * wat, "bird_duck_takeoff", "water"), (0.3 * wat, "bird_swan", "water"), (0.4 * wat, "bird_seagull", "water"),
                 (2.0 * tre + 0.3, "bird_songbird_day", "tree"), (1.0 * tre, "bird_cuckoo", "tree"), (1.0 * tre, "bird_woodpecker", "tree"), (0.8 * tre, "bird_jay", "tree"),
                 (1.5 * par + 0.4, "bird_crow", "park"), (0.7 * par, "bird_crow_flock", "park"), (0.8 * par + 0.2, "bird_magpie", "park"), (1.4 * par + 0.5, "bird_dove", "park"),
                 (1.0 * par + 0.4, "bird_pigeon", "park"), (0.6 * par + 0.3, "bird_pigeon_flock_takeoff", "park"), (1.2 * par + 0.4, "bird_sparrow", "park"),
                 (0.8 * town, "bird_swallow", None), (0.5 * town if 17 <= h < 20.5 else 0.0, "bird_swift", None), (0.3 * open_, "bird_hawk", None),
                 (0.4 * town, "dog_small", None), (0.4 * town, "dog_big", None), (0.2 * town, "dog_growl", None), (0.4 * town, "cat_meow", None),
                 (1.5 * open_ if (dawn and open_ > 0.4) else 0.0, "bird_rooster", None), (0.5 * open_, "bird_hen", None), (0.4 * open_ * tre, "cow_bell", "tree"),
                 (0.3 * open_, "sheep_bleat", None), (0.2 * open_, "donkey", None), (0.15 * par, "bee_buzz", "park")]
            if dawn:
                o += [(3.0 * par + 0.6, "bird_blackbird", "park"), (2.0 * par, "bird_songbird_day", "tree")]
            o += [(0.5 * town, "kids_laugh", None), (0.3 * town, "coughing", None), (0.2 * town, "sneeze", None), (0.4 * town, "scooter_bell", None),
                  (0.4 * town, "bicycle_pass", None), (0.4 * town, "window_open", None), (0.4 * town if 8 <= h < 12 else 0.0, "shutter_roll", None),
                  (0.4 * town, "door_slam", None), (0.3 * town, "door_knock", None), (0.3 * town, "laundry_flap", None), (0.2 * town, "baby_cry", None),
                  (0.3 * town if 5 <= h < 10 else 0.0, "garbage_truck", None), (0.3 * town if 5 <= h < 10 else 0.0, "sweeper_machine", None),
                  (0.2 * town, "clap_hands", None), (0.2 * town, "glass_bottle", None), (0.2 * town, "bin_clang", None), (0.3 * par, "whistle_ref", "park"),
                  (0.15 * par, "crowd_football_roar", "park"), (0.3 * par, "crowd_laugh", "park"), (0.1 * par, "crowd_cheer", "park"), (0.1 * par, "crowd_applause", "park"),
                  (0.3 * tre, "bird_tit", "tree"), (0.2 * open_, "bird_hoopoe", None), (0.3 * open_, "bird_stork_clatter", None), (0.4 * par, "bird_wings_flap", "park"),
                  (0.15 * open_, "horse_neigh", None), (0.1 * town, "fly_buzz", None), (0.25 * open_, "wind_gust", None), (0.15 * open_, "train_horn_distant", None)]
        o = [q for q in o if q[0] > 0.01 and aud.has_lib(q[1])]
        if not o:
            return
        r_ = rng.uniform(0, sum(q[0] for q in o))
        for w_, key, where in o:
            r_ -= w_
            if r_ <= 0:
                break
        pt = bio.find(fx_, fy_, where, rng, 80.0) if (bio and where) else None
        if pt is None:
            if where:
                return                                              # nowhere of that kind around: say nothing rather than a duck in a street
            a_, d_ = rng.uniform(0, 6.283), rng.uniform(20, 70)
            pt = (fx_ + d_ * math.cos(a_), fy_ + d_ * math.sin(a_))
        aud.at(key, pt[0], pt[1], rng.uniform(0.45, 0.8), 1.0, "ambient", 110.0, 10.0)

    def steps_and_passby(fx_, fy_):
        """Footsteps of the player on foot (surface by what is under the feet) and a whoosh for traffic passing close by."""
        wk = sim.walker
        if sim.mode != "car":
            v = math.hypot(wk.vx, wk.vy)
            run_ = wk.speed > 6.0 or wk.esc_on or wk.stair                                   # the same switch render.py uses for the run cycle
            n_ = int(wk.anim * 2.0 / gait_cycle(100 + getattr(sim, "lik", 0), run_) + 0.5)   # a foot lands twice per stride cycle (render._gait)
            fresh = n_ != sx.get("stepn", n_)
            sx["stepn"] = n_
            air = wk.z > 0.05 or wk.duck_t > 0.0                    # no feet on the ground: jumping, or crawling under a vehicle
            landed = sx.get("air", False) and not air and wk.z < 0.3
            jumped = air and not sx.get("air", False) and wk.duck_t <= 0.0 and wk.vz > 1.0
            sx["air"] = air
            car_near = any((b_.x - wk.x) ** 2 + (b_.y - wk.y) ** 2 < 9.0 for b_ in sim.bodies)       # within ~3 m of a vehicle: hopping over / landing by it
            if jumped:
                aud.play(("vault_car" if car_near else "jump_up") + rng.choice(("", "_b", "_c")), 0.5, rng.uniform(0.92, 1.08), "sfx", rng.uniform(0.46, 0.54))
            if not air and (landed or (v > 0.6 and wk.moving and fresh)):    # a jump ends with one step
                sf = world.surface(wk.x, wk.y)
                if world.wet(wk.x, wk.y, wk.az):
                    k_ = "puddle_step"
                elif sf == 2:
                    k_ = "step_wood"
                elif sf == 3 or sx["env"].get("park", 0) + sx["env"].get("tree", 0) < 0.25:
                    k_ = "step_run_asphalt" if run_ else "step_asphalt"
                else:
                    k_ = "step_grass" if sx["env"].get("park", 0) + sx["env"].get("tree", 0) > 0.5 else "step_dirt"
                if landed and k_ != "puddle_step":
                    k_ = k_.replace("step_run_", "land_").replace("step_", "land_")      # a landing is two feet, heavier than a step
                if not aud.lib.get(k_):                      # synthesized fallback: three variants so no two steps in a row are identical
                    k_ += rng.choice(("", "_b", "_c"))
                aud.play(k_, 0.55 if landed else (0.45 if run_ else 0.3), rng.uniform(0.9, 1.1), "sfx", rng.uniform(0.46, 0.54))
            if v > 0.6 and world.wet(wk.x, wk.y, wk.az) and t_game > sx["swim"]:
                sx["swim"] = t_game + 3.0
                aud.play("swim_stroke", 0.5, 1.0, "sfx")
        for c in sim.traffic.cars:
            if c.v > 3 and abs(c.x - fx_) < 14 and abs(c.y - fy_) < 14 and math.hypot(c.x - fx_, c.y - fy_) < 14 and sx["pass"].get(id(c), -9) < t_game - 9:
                sx["pass"][id(c)] = t_game
                prof = vehicles.ENGINE_SOUND[c.kind]
                aud.at("truck_passby" if prof == "engine_truck" else ("car_passby_fast" if c.v > 9 else "car_passby_slow"), c.x, c.y, 0.7, 1.0, "engine", 40.0, 6.0)
        if len(sx["pass"]) > 400:
            sx["pass"] = {k_: v_ for k_, v_ in sx["pass"].items() if v_ > t_game - 9}

    player_motor = engine_audio.Engine(aud)
    traffic_motor = engine_audio.Engine(aud, traffic=True)

    def doppler(b, lx, ly):
        """Pitch shift of a moving source: higher while it comes towards you, lower once it passes."""
        dx, dy = b.x - lx, b.y - ly
        d_ = math.hypot(dx, dy) or 1.0
        vx_, vy_ = (b.vx, b.vy) if hasattr(b, "vx") else (b.v * math.cos(b.h), b.v * math.sin(b.h))
        vr = (vx_ * dx + vy_ * dy) / d_
        return max(0.85, min(1.15, 343.0 / (343.0 + vr)))

    SIREN_NAMES = sorted(set(vehicles.SIREN_SOUND.values()))
    SIREN_CUT = 1.5                                              # a siren beyond 1.5x the half-view from the camera centre is not played

    def siren_gain(n):
        """n: the siren's distance from the camera centre in half-views (larger of x / y), 1 = screen edge.
        On screen it fades gently to 0.5 at the edge; off screen it falls steeply (cubic) to silence at SIREN_CUT."""
        if n <= 1.0:
            return 1.0 - 0.5 * n
        return 0.0 if n >= SIREN_CUT else 0.5 * (1.0 - (n - 1.0) / (SIREN_CUT - 1.0)) ** 3

    def pan_of(x, lx, d):
        return 0.5 + 0.45 * max(-1.0, min(1.0, (x - lx) / max(d, 12.0)))

    def handle_audio(fx_, fy_):
        car = sim.car if sim.mode == "car" else None
        player_motor.update(car, t_game, getattr(car, "drive_pedal", inp_last.get("throttle", 0)),
                            night=sim.clock.dark > vehicles.NIGHT)
        if car is not None and car is cockpit.car:
            cockpit.rpm, cockpit.gear = player_motor.rpm, player_motor.gear
        if not aud.ok or aud.muted or frame & 1:
            return
        aud.listener(fx_, fy_)
        aud.update()
        aud.set_zoom(max(0.0, min(1.0, (math.log(max(ppm, 1.0)) - math.log(3.0)) / (math.log(40.0) - math.log(3.0)))))        # camera height -> how much street / how much city bed
        tf = min(1.5, sim.clock.traffic) / 1.5
        hb_, hv_ = None, 0.0                                     # helicopter rotor: the loudest spinning one around
        for b_ in sim.bodies:
            if b_.kind in vehicles.FLY and b_.rpm > 0.02:
                v_ = b_.rpm * max(0.0, 1.0 - math.hypot(b_.x - fx_, b_.y - fy_) / 400.0) ** 2
                if v_ > hv_:
                    hb_, hv_ = b_, v_
        aud.loop("rotor", 0.9 * hv_, 0.55 + 0.45 * hb_.rpm if hb_ is not None else 1.0, "engine")
        if car is not None and car.kind not in vehicles.FLY:
            c = car
            aud.loop("screech", 0.595 if (c.slip > 3.0 and c.speed > 4) else 0.0, 0.9 + min(0.3, c.slip * 0.03), "sfx")
            hard_brake = inp_last.get("throttle", 0) < -0.5 and c.speed > 6
            aud.loop("screech", 0.204 if hard_brake else 0.0, 1.3, "sfx") if not (c.slip > 3.0 and c.speed > 4) else None   # brake squeal
            on_road = world.surface(c.x, c.y) in (2, 3)
            aud.loop("tyre_roll_asphalt", min(0.45, c.speed / 35.0) if on_road and c.speed > 2 else 0.0, 0.8 + c.speed / 60.0, "sfx")
            aud.loop("tyre_gravel", min(0.45, c.speed / 25.0) if not on_road and c.speed > 2 else 0.0, 0.8 + c.speed / 60.0, "sfx")
        else:
            for nm in ("screech", "tyre_roll_asphalt", "tyre_gravel"):
                aud.loop(nm, 0.0)
        if frame & 3 == 0:
            # Slight preference for the current car prevents chatter between adjacent lanes.
            near_c, best_d = None, 45.
            for c in sim.traffic.cars:
                if (c.v > .5 or vehicles.STYLE[c.kind] in ("bus", "truck")) and abs(c.x - fx_) < 45 and abs(c.y - fy_) < 45:
                    d_ = math.hypot(c.x - fx_, c.y - fy_)
                    score = d_ * (.88 if c is traffic_motor.car else 1.)
                    if d_ < 45 and score < best_d:
                        near_c, best_d, nd = c, score, d_
            for cv_ in sim.crews.convoys:
                for v_ in cv_.veh:
                    b_ = v_[0]
                    d_ = math.hypot(b_.x - fx_, b_.y - fy_)
                    if b_ is not car and d_ < best_d:
                        near_c, best_d, nd = b_, d_, d_
            if near_c is None:
                traffic_motor.update(None, t_game)
            else:
                traffic_motor.update(near_c, t_game, volume=(1 - nd / 45) ** 1.5,
                                     pan=pan_of(near_c.x, fx_, nd), doppler=doppler(near_c, fx_, fy_),
                                     night=sim.clock.dark > vehicles.NIGHT)
            hw_, hh_ = sw / (2.0 * ppm), sh / (2.0 * ppm)            # half the ground the camera shows at this zoom (wide in the helicopter)
            best, near_v = {}, {}                                    # per siren sound: the vehicle closest to the view, in view units

            def siren_at(v):
                n_ = max(abs(v.x - cam_x) / hw_, abs(v.y - cam_y) / hh_)          # 1 = on the screen edge, 1.5 = half a half-view beyond it
                nm_ = vehicles.SIREN_SOUND[v.kind]
                if n_ < best.get(nm_, SIREN_CUT):
                    best[nm_], near_v[nm_] = n_, v
            for c in sim.traffic.cars:
                if c.kind in vehicles.SIREN_SOUND and c.v > 3:
                    siren_at(c)
            for b in sim.bodies:
                if b.kind in vehicles.SIREN_SOUND and getattr(b, "siren", False) and b.alive:
                    siren_at(b)
            for nm in SIREN_NAMES:                                   # by sound, not by kind: the Maritsa shares the police siren
                v = near_v.get(nm)
                if v is None:
                    aud.loop(nm, 0.0, 1.0, "sfx")
                    continue
                d_ = math.hypot(v.x - fx_, v.y - fy_)
                aud.loop(nm, 0.55 * siren_gain(best[nm]), doppler(v, fx_, fy_), "sfx", pan_of(v.x, fx_, d_))
            spraying = any(j.kind == "fire" and j.state == "work" and math.hypot(j.x - fx_, j.y - fy_) < 60
                           and any(c.pose == "spray" for c in j.crew) for j in sim.services.jobs)
            fire_spray = 0.4 if spraying else 0.0
            road_spray = sim.crews.sound(aud, fx_, fy_, rng)
            aud.loop("spray", max(fire_spray, road_spray), 1.0, "sfx")
        dk = sim.clock.dark
        amb_state["dens"] += (density_at(fx_, fy_) - amb_state["dens"]) * 0.02
        dn = amb_state["dens"]
        if frame & 3 == 0:                                       # ambient beds ease smoothly: 15 Hz is imperceptible and saves ~75% audio CPU
            aud.loop("construction", 0.55 * max(0.0, 1.0 - sim.works.nearest(fx_, fy_) / works_mod.HEAR) ** 1.5, 1.0, "ambient")
            near_peds = sum(1 for p in sim.peds.list if p.mode == "walk" and abs(p.x - fx_) < 40 and abs(p.y - fy_) < 40)
            aud.loop("city", 0.1 + 0.3 * dn * (0.4 + 0.6 * tf))
            aud.loop("traffic", 0.45 * dn * tf)
            aud.loop("crowd", min(0.5, near_peds * 0.03 + 0.25 * dn * sim.clock.peds / 1.5) * (1.0 - 0.6 * dk))
            aud.loop("wind", 0.28 * (1.0 - dn))
            if bio is not None and t_game >= sx["chk"]:
                sx["chk"] = t_game + 0.25
                pl_ = places.where(fx_, fy_)
                sx["place"] = (pl_ or "").lower()
                for k_, v_ in bio.at(fx_, fy_).items():
                    sx["env"][k_] = sx["env"].get(k_, 0.0) + (v_ - sx["env"].get(k_, 0.0)) * 0.25
            e_ = sx["env"]
            green = min(1.0, (e_["park"] + e_["tree"]) * 2.5)
            day = max(0.0, 1.0 - dk * 1.6)
            aud.loop("birds", day * (0.5 * (1.0 - 0.7 * dn) + 0.3 * green))
            aud.loop("amb_park_day", 0.5 * day * min(1.0, e_["park"] * 3) * (1.0 - 0.5 * dn))
            aud.loop("amb_forest_day", 0.55 * day * min(1.0, e_["tree"] * 3))
            aud.loop("amb_forest_night", 0.5 * dk * min(1.0, e_["tree"] * 3))
            aud.loop("amb_dawn_chorus", 0.5 * green * (1.0 if 4.5 <= sim.clock.hour < 7.5 else 0.0))
            aud.loop("amb_river_vardar", 0.55 * min(1.0, e_["water"] * 5))
            aud.loop("amb_river_ducks", 0.45 * day * min(1.0, e_["water"] * 4))
            aud.loop("amb_street_night", 0.4 * dk * dn)
            aud.loop("amb_cafe_terrace", 0.4 * day * min(1.0, near_peds / 8.0) * dn)
            aud.loop("amb_bridge_traffic", 0.5 * (1.0 if world.surface(fx_, fy_) == 2 else 0.0) * tf)
            aud.loop("frog_chorus", 0.35 * dk * min(1.0, e_["water"] * 4))
            aud.loop("amb_industrial", 0.5 * min(1.0, e_.get("ind", 0) * 4))
            aud.loop("amb_square_day", 0.5 * day * min(1.0, e_.get("plaza", 0) * 5))
            aud.loop("amb_pigeons_square", 0.4 * day * min(1.0, e_.get("plaza", 0) * 5))
            aud.loop("amb_city_far", 0.55 * (1.0 - aud.zoom) ** 1.2 * (0.4 + 0.6 * dn))
            aud.loop("amb_wind_high", 0.5 * (1.0 - aud.zoom) ** 1.5)
            aud.loop("amb_playground", 0.5 * day * min(1.0, e_.get("play", 0) * 5))
            aud.loop("amb_football_pitch", 0.4 * day * min(1.0, e_.get("pitch", 0) * 5))
            aud.loop("amb_lake_shore", 0.5 * min(1.0, e_.get("lake", 0) * 5))
            aud.loop("amb_creek", 0.4 * min(1.0, e_.get("creek", 0) * 6))
            aud.loop("amb_railway", 0.45 * min(1.0, e_.get("rail", 0) * 8))
            aud.loop("amb_wind_trees", 0.4 * min(1.0, e_["tree"] * 3) * (1.0 - dn))
            aud.loop("amb_meadow_day", 0.4 * day * (1.0 - dn) * (1.0 if e_["park"] > 0.15 and e_["tree"] < 0.1 else 0.0))
            if sx["h0"] is None:
                sx["h0"] = world.ground_y(fx_, fy_)
            aud.loop("amb_hill_wind", 0.5 * max(0.0, min(1.0, (world.ground_y(fx_, fy_) - sx["h0"] - 40.0) / 80.0)))
            slow_n = sum(1 for c in sim.traffic.cars if c.v < 1.5 and abs(c.x - fx_) < 50 and abs(c.y - fy_) < 50)
            aud.loop("amb_traffic_jam", 0.55 * min(1.0, max(0.0, slow_n - 3) / 5.0))
            aud.loop("amb_street_quiet", 0.35 * day * (1.0 if 0.25 < dn < 0.8 and tf < 0.5 else 0.0))
            aud.loop("amb_courtyard", 0.3 * day * max(0.0, dn - 0.6) * 2.5)
            aud.loop("street_lamp_buzz", 0.2 * dk * dn)
            aud.loop("neon_buzz", 0.2 * dk * (1.0 if dn > 0.7 else 0.0))
            hz_ = zlib.crc32(f"{int(fx_ // 300)},{int(fy_ // 300)}".encode()) % 13               # a few city blocks get their own event: a party, a market, a wedding ...
            hr_ = sim.clock.hour
            aud.loop("amb_night_party", 0.3 * dk * (1.0 if hz_ == 1 and dn > 0.4 else 0.0))
            aud.loop("amb_market_morning", 0.4 * (1.0 if hz_ in (2, 3) and 6 <= hr_ < 13 and dn > 0.4 else 0.0))
            aud.loop("amb_wedding_distant", 0.35 * (1.0 if hz_ == 4 and 14 <= hr_ < 23 else 0.0))
            band = sim.neighbourhood.life.active
            volume = 0.3 * day * (1.0 if hz_ == 5 and dn > 0.5 else 0.0)
            if band and band.kind=="music":
                volume = max(volume,.74*max(0.,1.-math.dist(sim.focus()[:2],band.start[:2])/42.)
                             * min(1.,band.t*.22,max(0.,band.duration-band.t)*.55))
            aud.loop("street_musician_accordion",volume)
            aud.loop("power_transformer_hum", 0.25 * (1.0 if hz_ == 6 else 0.0))
            aud.loop("amb_bazaar", 0.6 * day * (1.0 if "чаршија" in sx["place"] else 0.0))
            if int(hr_) != sx["hour"]:
                if sx["hour"] >= 0 and dn > 0.5:
                    aud.play("clock_tower", 0.3, 1.0, "ambient")
                sx["hour"] = int(hr_)
            fire_d = min((math.hypot(b.x - fx_, b.y - fy_) for b in sim.bodies if b.burn > 0.5 and abs(b.x - fx_) < 70 and abs(b.y - fy_) < 70), default=99.0)
            aud.loop("fire_crackle", 0.6 * max(0.0, 1.0 - fire_d / 70.0), 1.0, "sfx")
            near_site = min(sim.works.sites, key=lambda s_: math.hypot(s_[0] - fx_, s_[1] - fy_), default=None) if sim.works.open() else None
            sd_ = math.hypot(near_site[0] - fx_, near_site[1] - fy_) if near_site else 1e9
            prox = max(0.0, 1.0 - sd_ / works_mod.HEAR)
            aud.loop("concrete_mixer", 0.5 * prox * prox, 1.0, "ambient")
            aud.loop("jackhammer", 0.5 * prox * prox * (1.0 if near_site and int(near_site[0] + near_site[1]) % 3 == 0 else 0.0), 1.0, "ambient")
            if near_site and t_game >= sx["wnext"] and sd_ < works_mod.HEAR:
                sx["wnext"] = t_game + rng.uniform(1.2, 4.0)
                aud.at(rng.choice(("hammer", "hammer", "hammer_steel", "drill", "metal_clank", "metal_clank", "angle_grinder", "shovel_gravel", "saw_wood",
                                   "fence_rattle", "wheelbarrow", "tin_roof_bang", "truck_reverse_beep", "crane_hum")),
                       near_site[0] + rng.uniform(-8, 8), near_site[1] + rng.uniform(-8, 8), 0.7, 1.0, "ambient", works_mod.HEAR, 12.0)
            aud.loop("cicadas", 0.3 * day * (1.0 - dn) * min(1.0, 0.3 + green) * (1.0 if 5 <= (sim.clock.hour // 1) <= 19 else 0.0))
            aud.loop("crickets", 0.32 * max(0.0, dk * 1.4 - 0.3) * (1.0 - 0.5 * dn))
        if frame & 3 == 0:
            steps_and_passby(fx_, fy_)
        sx["next"] -= 1 / 60.0
        if bio is not None and sx["next"] <= 0:
            sx["next"] = rng.uniform(2.5, 7.0) * (1.0 + 1.5 * dn)
            wildlife(fx_, fy_, dn, dk)
        amb_state["next"] -= 1 / 60.0
        if amb_state["next"] <= 0:
            amb_state["next"] = rng.uniform(14, 40)
            r_ = rng.random()
            if r_ < 0.3:
                aud.play("dog", 0.25 + 0.2 * (1 - dn), rng.uniform(0.8, 1.2), "ambient")
            elif r_ < 0.5 and dn > 0.3:
                aud.play("horn", 0.03, rng.uniform(0.8, 1.1), "ambient")
            elif r_ < 0.65:
                aud.play("bell", 0.25, rng.uniform(0.9, 1.1), "ambient")

    inp_last = {}

    # ------------------------------------------------------------------ main loop
    tp_idx = -1
    snap = False
    last_phase = None
    hitch_t0 = time.perf_counter()
    fps_acc.update(t=hitch_t0, cm=time.thread_time(), cp=time.process_time())
    last_stream = hitch_t0
    win_focus = True
    insp = liveinspect.Inspector(ROOT, log, hud.set_banner)
    _t_run0 = time.monotonic()
    _shot_at, _, _shot_path = a.screenshot_after.partition(":")
    _shot_at = float(_shot_at) if _shot_at else 0.0

    def poll_speech():
        res = spk.poll()
        if res is not None:
            key, pcm, sr_ = res
            vol_, prio_, _t, gain_ = pend_say.pop(key, (0.0, False, 0.0, 1.0))
            if vol_ > 0 and (prio_ or not aud.speaking()):      # stale or overlapping lines are dropped
                aud.speak(pcm, vol_, sr_, muffle=aud.cabin and not prio_, gain=gain_, who=key[1])

    import mowing
    sim.mowing = mowing.Shift() if mpg is None and not a.demo else None
    sim.rap = None
    sim.ajvar = None
    local_request = local_offer = None
    sim.fishing = None
    fishing_test = a.test and os.environ.get("SK242_TEST_FISHING")
    if sim.mowing:
        from sandboxes.activities.ajvar import city as ajvar_city
        from sandboxes.runtime import manager as sandbox_manager, sites as activity_sites
        sim.sandbox_data = getattr(sim, "sandbox_data", {})
        menu_mod.host = cfg, apply_cfg
        from sandboxes.activities.rap import city as rap_city
        sim.rap = rap_city.Circles(world)
        hud.sites.extend(("rap", x, z, title, None, 0.) for i, (x, z, _, title) in enumerate(rap_city.SITES)
                         if i in sim.rap.heights)
        sim.ajvar = ajvar_city.Courtyards(ajvar_city.sites(world))
        hud.sites.extend(("ajvar", x, z, "Сезона на ајвар (8–20 ч.)", None, 0.) for x, z in sim.ajvar.locations)
    import carwash
    import equipment
    wheel = None
    wheel_icons = hud.gear_icons = {}
    wait_release = False
    binoculars = False
    wash = None
    sim.wash_enabled = mpg is None
    sim.pigeon = None
    sim.flock = None
    if mpg is None and not a.demo:
        def flock_invite():
            from sandboxes.activities.pigeon.invite import Invite
            return Invite()
        sim.flock = optional("pigeon invite", flock_invite)

    def pigeon_begin(code, home=None):
        from sandboxes.activities.pigeon import game as pigeon_game
        return pigeon_game.begin(
            code, home, sim=sim, world=world, renderer=renderer, streamer=streamer, present=present, particles=particles, popups=popups, aud=aud,
            night=night, sunshadow=sunshadow, selfie=selfie, cockpit=cockpit, guard=guard, river=vardar, afloat=afloat, spray=spray, wx=wx, cfg=cfg, ring_want=ring_want, handle_events=handle_events,
            handle_audio=handle_audio, time=lambda: t_game, apply=apply_cfg)
    if res_.startswith("pigeon"):
        sim.pigeon = pigeon_begin(res_)
    while not rl.window_should_close():
        if a.quit_after and time.monotonic() - _t_run0 > a.quit_after:
            break
        frame_start = time.perf_counter()
        dt_real = rl.get_frame_time()
        raw_dt = min(dt_real, 0.05)
        if dt_smooth is None or dt_real > 0.15:
            dt_smooth = raw_dt if raw_dt > 0.0 else 1 / 60
        else:
            dt_smooth += (raw_dt - dt_smooth) * 0.25
        dt = 1 / 60 if a.test else dt_smooth
        if present_mod.pending_quit:                    # the exit button was pressed inside the frame buffer
            present_mod.pending_quit = False
            present_mod.off()
            if font.confirm_quit(True):
                break
        sw, sh = (int(v) for v in a.size.lower().split("x")) if a.size else settings_mod.RESOLUTIONS[cfg["resolution"]]
        reconstruct = cfg["reconstruct"] and sim.missions.modal is None and not sim.stations.manual
        present.activate(sw, sh, reconstruct)
        present.hdr_adapt = bool(cfg["hdr_adapt"])
        selfie.hdr_adapt = present.hdr_adapt
        renderer.jitter = present.jitter
        renderer.motion = present.motion
        if present.resolve is not None:
            present.resolve.debug = cfg["render_view"]
        if sim.pigeon:
            frame += 1
            t_game += dt
            sim.pigeon.frame(sw, sh, dt)
            if sim.pigeon.leave and sim.pigeon.home:               # joined a flock in the city: back into the own body
                sim.pigeon.close()
                sim.pigeon = None
                mouse_grab, wait_release, dt_smooth = False, True, None
                rl.poll_input_events()
            elif sim.pigeon.leave:
                restart_menu = [] if sim.pigeon.quit else ["--return-title"]
                sim.pigeon.close()
                break
            continue
        if sim.fishing and sandbox_manager.wanted:              # the settings button of its own menu
            if not sandbox_manager.settings(aud):
                break
            dt_smooth = None
            continue
        sim.missions.enabled = mpg is None and not a.demo
        if sim.rap and (sim.missions.modal or sim.stations.manual or sim.mowing.active):
            sim.rap.silence()
        if sim.missions.modal or sim.stations.manual or (sim.mowing and sim.mowing.active) or (sim.ajvar and sim.ajvar.request) or local_request:
            monuments.reset(aud)
        if sim.ajvar and (sim.ajvar.request or local_request):
            sim.rap.silence()
            activity, site = local_request or ("ajvar", sim.ajvar.request)
            local_request = sim.ajvar.request = None
            if not (sim.missions.active or sim.missions.modal or sim.mowing.active or sim.stations.manual):
                aud.set_duck(.1)
                try:
                    seed = sim.clock.day*101 + sim.sandbox_data.get("made", 0) + 1
                    if activity != "ajvar":
                        seed += int(sim.clock.hour*60)
                    if activity == "fishing":
                        from sandboxes.activities.fishing import Scene as Fishing
                        sim.fishing = Fishing(sim, sim.sandbox_data, site, seed)
                        sim.fishing.prepare(0 if aud.muted else aud.master*aud.bus["sfx"])
                        font.clear_latch()
                    elif not sandbox_manager.run(activity, sim, site, seed=seed, aud=aud,
                                                 volume=0 if aud.muted else aud.master*aud.bus["sfx"]):
                        break
                except Exception:
                    if sim.fishing:
                        sim.fishing.close()
                        sim.fishing = None
                    log("[" + activity + "] " + traceback.format_exc())
                    hud.set_banner("Мини-играта не можеше да се вчита.", 4.)
                finally:
                    aud.set_duck(1.)
                    car_radio.apply_duck()
                    cabin_music.apply_duck()
                    wait_release = True
                    dt_smooth = None
                continue
        if sim.mowing and sim.mowing.active:
            if not mouse_grab:
                rl.disable_cursor()
                mouse_grab = True
            poll_speech()
            sim.mowing.frame(sim, renderer, particles, present, aud, say, sw, sh, dt_real, t_game)
            if not sim.mowing.active:
                rl.enable_cursor()
                mouse_grab = False
                wait_release = True
                dt_smooth = None
            continue
        if sim.stations.manual:
            if mouse_grab:
                rl.enable_cursor()
                mouse_grab = False
            if wash is None:
                wash = carwash.Wash(sim, aud.master*aud.bus.get("sfx", 1.) if aud.ok and not aud.muted else 0.)
            aud.update(paused=True)
            aud.reap()
            rl.begin_drawing()
            try:
                sim.stations.manual = wash.frame(sw, sh, dt_real, present)
            finally:
                rl.end_drawing()
            if not sim.stations.manual:
                wash.close()
                wash = None
                font.clear_latch()
            continue
        flight = sim.missions.active and sim.missions.active.get("case")
        if flight and flight.get("flying"):
            from missions import pigeon
            if mouse_grab:
                rl.enable_cursor()
                mouse_grab = False
            if mission_audio_ducked:
                aud.stop_speech()
                spk.flush()
                mission_say_key = None
                mission_audio_ducked = False
                aud.set_duck(1.0)
                car_radio.apply_duck()
                cabin_music.apply_duck()
            pigeon.frame(sim, flight, sw, sh, dt_real, renderer, streamer, ring_want,
                         present, particles, t_game, aud, night)
            dt_smooth = None
            continue
        if sim.missions.modal is not None:
            if mouse_grab:
                rl.enable_cursor()
                mouse_grab = False
            if not mission_audio_ducked:
                mission_audio_ducked = True
                aud.set_duck(0.1)
                car_radio.apply_duck()
                cabin_music.apply_duck()
                pend_say.clear()
                spk.flush()
                aud.stop_speech()
            nkey, ntext = sim.missions.narration()
            if nkey != mission_say_key and ntext:
                mission_say_key = nkey
                pend_say.clear()
                spk.flush()
                aud.stop_speech()
                spk.request(nkey, ntext, "", clear=True)
            latest_narration = None
            while (res := spk.poll()) is not None:
                if res[0] == mission_say_key:
                    latest_narration = res
            if latest_narration is not None:
                _rkey, pcm, sr_ = latest_narration
                aud.speak(pcm, 1.0, sr_, muffle=False, gain=1.0, clear=True)
            guard.run("chase music", chase_music.update, dt, sim.wanted, cfg["vol_chase"], enabled=not aud.muted)
            aud.update(paused=True)
            aud.reap()
            rl.begin_drawing()
            present.begin()
            repeat_narration = False
            try:
                repeat_narration = bool(mission_briefing.draw(sim.missions, sim, sw, sh))
            finally:
                present.end(False, False)
                rl.end_drawing()
            if sim.missions.modal is None:
                mission_say_key = None
                mission_audio_ducked = False
                pend_say.clear()
                spk.flush()
                aud.stop_speech()
                aud.set_duck(1.0)
                car_radio.apply_duck()
                cabin_music.apply_duck()
                dt_smooth = None
                font.clear_latch()
            elif repeat_narration:
                nkey, ntext = sim.missions.narration()
                if ntext:
                    mission_say_key = nkey
                    pend_say.clear()
                    spk.flush()
                    aud.stop_speech()
                    spk.request(nkey, ntext, "", clear=True)
            hitch_t0 = time.perf_counter()
            frame_ms.clear()
            fps_acc.update(t=hitch_t0, n=0, ms={}, cm=time.thread_time(), cp=time.process_time(), cpus=set())
            continue
        elif mission_audio_ducked:
            mission_say_key = None
            mission_audio_ducked = False
            aud.set_duck(1.0)
            car_radio.apply_duck()
            cabin_music.apply_duck()
        focused_now = bool(rl.is_window_focused())
        opening = (not sim.fishing and wheel is None and not a.test and frame > 0 and focused_now
                   and rl.is_key_pressed(equipment.KEY) and not rl.is_key_down(rl.KEY_LEFT_ALT)
                   and not rl.is_key_down(rl.KEY_RIGHT_ALT) and sim.mode == "foot"
                   and not sim.riding and not sim.train_ride and not getattr(sim, "jack", None)
                   and sim.walker is not None and sim.walker.health > 0
                   and not (show_map or selfie.active or pois.busy or insp.active or want_menu
                            or encounter_menu is not None or sim.missions.wants_action_keys()
                            or (sim.compounds and sim.compounds.bust)))
        if opening:
            if mouse_grab:
                rl.enable_cursor()
                mouse_grab = False
            wheel = equipment.Wheel(sim, binoculars)
            pointer = rl.get_mouse_position()
            wheel.pointer = pointer.x, pointer.y
            font.clear_latch()
        wheel_frame = wheel is not None
        selection = None
        if wheel_frame:
            if mpg is None:
                dt *= .02
            if (sim.mode != "foot" or sim.walker is None or sim.walker.health <= 0
                    or (sim.compounds and sim.compounds.bust) or sim.missions.wants_action_keys()):
                selection = "cancel"
            elif not opening:
                selection = wheel.update(sw, sh)
            if selection:
                if selection == "locate":
                    key_ = wheel.key(wheel.group)
                    hud.wp, hud.wp_t = wheel.nearest[key_][1:], 0.
                    hud.set_banner(fieldgear.NAMES[key_] + "   •   " + "Означено на картата", 2.)
                elif selection != "cancel":
                    binoculars = not sim.kit and selection == "binoculars" and not binoculars
                    if selection == "quest":
                        if not sim.missions.prompt(sim).startswith("[F]") or not sim.missions.interact(sim):
                            sim.missions.review()
                    elif selection == "gps":
                        sim.mission_gps.toggle(sim)
                    elif sim.kit or selection != "camera":
                        equipment.equip(sim, selection)
                wheel = None
                wait_release = True
                font.clear_latch()
            else:
                wheel.prepare(wheel_icons)
        if sim.fishing:
            # Block gameplay input like the wheel, without its slow-motion clock.
            wheel_frame = True
        if focused_now != win_focus:
            win_focus = focused_now
            log(f"[window] {'focus gained' if focused_now else 'focus lost'} fullscreen={is_borderless()}")
        frame += 1
        t_game += dt
        sim.cfg_ignore_law = bool(cfg.get("debug_nolaw"))          # debug: police and army leave you alone (session only)
        if getattr(sim, "wanted", None) is not None:
            sim.wanted.sync_cfg(cfg)                                   # debug switch + star picker (session only)
        # ------------------------------------------------ input
        enter_pressed = False
        if not wheel_frame:
            insp.begin_frame(sim, world, t_game)
        if a.test and os.environ.get("SK242_TEST_INSPECT"):
            insp.selftest(sim, frame, int(os.environ["SK242_TEST_INSPECT"]))
        if a.test and not fishing_test:
            t = frame / 60.0
            thr = 1.0 if (frame // 400) % 2 == 0 else (-1.0 if frame % 400 > 330 else 0.0)
            inp = {"throttle": thr, "steer": 0.55 * math.sin(t * 0.7), "handbrake": (frame % 300) > 250, "horn": frame % 200 == 150,
                   "move": (0.5 * math.sin(t), 1.0), "run": frame % 120 > 60}
        if a.test and not perf_capture and not fishing_test:
            if frame == 240:
                enter_pressed = True                       # step out
            if 245 < frame < 330:
                inp["move"] = (0.0, 0.0)
                inp["attack"] = frame % 14 == 0
                inp["jump"] = frame in (300, 322)
            if os.environ.get("SK242_TEST_CREW") not in (None, "") and sim.walker is not None and sim.crews.convoys and sim.crews.convoys[0].veh:   # watch the crew from the pavement
                b_ = sim.crews.convoys[0].veh[int(os.environ.get("SK242_TEST_CREW", "0") or 0) % len(sim.crews.convoys[0].veh)][0]
                sim.walker.x, sim.walker.y = b_.x - math.cos(b_.h + 1.57) * 4.0, b_.y - math.sin(b_.h + 1.57) * 4.0
                sim.walker.lx, sim.walker.ly = sim.walker.x, sim.walker.y
                inp["move"], inp["run"] = (0.0, 0.0), False
            if os.environ.get("SK242_TEST_MALL") and sim.walker is not None:       # walk in at a GTC door (west/east/north/south), look round
                d_ = next(q_ for q_ in mall_mod.DOORS if q_[0] == os.environ["SK242_TEST_MALL"])
                if frame == 2:
                    a_, n_ = (d_[2] + d_[3] * 1.0, d_[4]) if d_[1] == "a" else (d_[4], d_[2] + d_[3] * 1.0)
                    sim.walker.x, sim.walker.y = mall_mod.to_world(a_, n_)
                    sim.walker.h = mall_mod.ANG + ((math.pi if d_[3] > 0 else 0.0) if d_[1] == "a" else -d_[3] * math.pi / 2)    # facing in
                inp["move"], inp["run"] = (float(os.environ.get("SK242_TEST_MALL_TURN", "0")) if frame > 150 else 0.0, 1.0 if frame < 330 else 0.0), False
                if os.environ.get("SK242_TEST_MALL_OUT") and frame > 120:      # turn round and walk back out of the door
                    inp["move"] = (1.0, 0.0) if frame < 120 + int(math.pi / 3.4 * 60) else (0.0, 1.0)
                inp["attack"] = inp["jump"] = False
                enter_pressed = False
                if os.environ.get("SK242_TEST_MALL_KEY"):                    # stand at the door: F in, F out, F in, then teleport away
                    inp["move"] = (0.0, 0.0)
                    enter_pressed = frame in (10, 60, 110)
                    if frame == 200:
                        sim.teleport(300.0, -200.0)
                if frame % 50 == 0 or frame in (11, 61, 111, 201, 230) or 300 < frame < 316 or 240 < frame < 300 and sim.walker.health < 100 and not getattr(sim, "_mt_", 0):
                    sim._mt_ = sim.walker.health < 100
                    print([(p_.mode, vehicles.PED_NAMES[p_.arch]) for p_ in sim.peds.list if gtc.in_hall(p_.x, p_.y)], getattr(sim.walker, "land_v", 0))
                    print("mall test", frame, [round(c_, 1) for c_ in mall_mod.to_local(sim.walker.x, sim.walker.y)], "indoor" if sim.walker.indoor else "outdoor", round(sim.walker.az or 0, 2), "hp", round(sim.walker.health), sim.walker.cause, sum(1 for p_ in sim.peds.list if gtc.in_hall(p_.x, p_.y)))
            if os.environ.get("SK242_TEST_BIRDS") and sim.walker is not None:      # one of each, right in front of the camera
                inp["move"], inp["run"] = (0.0, 0.0), False
                if frame == 60:
                    for k_, sp_ in enumerate(("pigeon", "crow", "pigeon", "crow", "pigeon", "crow")):
                        b_ = birds_mod.Bird(sim.walker.x + 3.0 + 1.6 * (k_ % 3), sim.walker.y - 3.0 + 3.0 * (k_ // 3), sp_, random.Random(k_))
                        b_.z = b_.gy = sim.w.ground_y(b_.x, b_.y)
                        b_.state, b_.t = "idle", 99.0
                        sim.birds.live.append(b_)
                sim.birds.spawn_t = 9.0
            if os.environ.get("SK242_TEST_DOGS") and sim.walker is not None:       # stand still beside the nearest stray and pet it
                inp["move"], inp["run"] = (0.0, 0.0), False
                if frame == 100:
                    wk_ = sim.walker
                    if not sim.dogs.live:                    # none spawned near here: put two beside the player
                        for k_ in range(2):
                            sim.dogs.live.append(dogs_mod.Dog(wk_.x + 3.0 + k_, wk_.y + 2.0 * k_, random.Random(k_), (wk_.x, wk_.y), ("test", k_, 0)))
                    q_ = min(sim.dogs.live, key=lambda q: (q.x - wk_.x) ** 2 + (q.y - wk_.y) ** 2)
                    wk_.x, wk_.y, wk_.h = q_.x - 1.0, q_.y, 0.0
                    q_.state, q_.t = "idle", 9.0
                if frame == 110:
                    sim.walker.atk_cd = 0.0
                    sim.attack()
            if frame == 30 and sim.mode == "car":          # emergency services: a dead pedestrian and a burning wreck
                from actors import Ped
                px_, py_ = sim.car.x, sim.car.y
                d_ = Ped()
                d_.x, d_.y, d_.mode, d_.t, d_.arch = px_ + 25, py_ + 3, "dead", 8.0, 0
                sim.peds.list.append(d_)
                wr = Body(px_ - 30, py_ + 8, 0.3, 1, 2)
                wr.set_health(0.0)
                wr.burn, wr.empty = 1.0, True
                sim.bodies.append(wr)
            if frame == 2:                                 # decal check: a skid line and a blood blob next to the player
                fx_, fy_, _a, _b = sim.focus()
                streamer.add_decal(("l", fx_ - 6, fy_ + 3, fx_ + 6, fy_ + 4, 0.25, (8, 8, 10, 200)))
                streamer.add_decal(("d", fx_ + 3, fy_ + 6, 1.2, (150, 20, 24, 220)))
            if os.environ.get("SK242_TEST_PAD") and sim.walker is not None and getattr(sim, "polpads", None) and frame == 20:       # stand next to a police helipad
                pad_ = sim.polpads[int(os.environ["SK242_TEST_PAD"]) % len(sim.polpads)]
                sim.walker.x, sim.walker.y, sim.walker.az = pad_["x"] - 13.0, pad_["y"] + 3.0, None
            if os.environ.get("SK242_TEST_STARS") and sim.walker is not None and getattr(sim, "wanted", None) is not None:     # wanted level: stars at frame 30, then the units are set down in the picture
                if frame == 30:
                    cfg["debug_stars"] = int(os.environ["SK242_TEST_STARS"])
                if frame == 150:
                    for i_, u_ in enumerate(u_ for u_ in sim.wanted.units if u_.body is not None):
                        b_ = u_.body
                        b_.x, b_.y, b_.h = sim.walker.x + math.cos(sim.walker.h) * (9.0 + 7.0 * i_ if b_.kind not in vehicles.FLY else 3.0), sim.walker.y + math.sin(sim.walker.h) * (9.0 + 7.0 * i_ if b_.kind not in vehicles.FLY else 3.0) + (3.0 if i_ % 2 else -3.0), sim.walker.h + math.pi
                        if b_.kind in vehicles.FLY:
                            b_.az = sim.w.ground_y(b_.x, b_.y) + 9.0
            if frame == 242 and sim.walker is not None and os.environ.get("SK242_TEST_WEAPON"):    # e.g. bat: check the swing
                sim.walker.weapon, sim.walker.ammo = os.environ["SK242_TEST_WEAPON"], 99
            if frame == 250 and sim.walker is not None:    # a volunteer for the fistfight
                from actors import Ped
                q_ = Ped()
                q_.x, q_.y, q_.h, q_.arch, q_.hp = sim.walker.x + 1.0 * math.cos(sim.walker.h), sim.walker.y + 1.0 * math.sin(sim.walker.h), 0.0, 0, 40.0
                q_.e, q_.mode, q_.t = 0, "rage", 999.0
                sim.peds.list.append(q_)
            if frame == 290 and sim.walker is not None and sim.kiosks and not os.environ.get("SK242_TEST_MALL"):
                k_ = sim.kiosks[0]
                sim.walker.x, sim.walker.y = k_[0] + 1.6, k_[1]
                sim.walker.health = 40
            if frame == 292:
                inp["buy"] = 1
            if frame == 315 and sim.mode == "foot":
                sim.teleport(300.0, -200.0)
            if frame == 330 and sim.mode == "foot" and sim.traffic.cars:
                c = sim.traffic.cars[0]
                sim.walker.x, sim.walker.y = c.x + 2.0, c.y + 1.0
            if frame == 336:
                enter_pressed = True                       # hijack a traffic car
            if frame == 700 and sim.mode == "car":
                sim.car.set_health(0.0)                      # test: burn + explode
        elif wheel_frame or fishing_test:
            inp = dict(move=(0, 0), attack=False, buy=None, jump=False, throttle=0, steer=0,
                       run=False, horn=False, handbrake=False, respawn=False)
        elif not a.test:
            down = rl.is_key_down
            inp = {
                "throttle": (down(rl.KEY_W) or down(rl.KEY_UP)) - (down(rl.KEY_S) or down(rl.KEY_DOWN)),
                "steer": (down(rl.KEY_D) or down(rl.KEY_RIGHT)) - (down(rl.KEY_A) or down(rl.KEY_LEFT)),
                "handbrake": down(rl.KEY_SPACE), "horn": rl.is_key_pressed(rl.KEY_H),
                "respawn": rl.is_key_pressed(rl.KEY_R),
                "move": (((down(rl.KEY_D) or down(rl.KEY_RIGHT)) - (down(rl.KEY_A) or down(rl.KEY_LEFT))),
                         ((down(rl.KEY_W) or down(rl.KEY_UP)) - (down(rl.KEY_S) or down(rl.KEY_DOWN)))),
                "run": down(rl.KEY_LEFT_SHIFT) or down(rl.KEY_RIGHT_SHIFT),
                "attack": down(rl.KEY_LEFT_CONTROL) or down(rl.KEY_RIGHT_CONTROL),
                "jump": rl.is_key_pressed(rl.KEY_SPACE),
                "buy": next((i for i, k in enumerate((rl.KEY_ONE, rl.KEY_TWO, rl.KEY_THREE, rl.KEY_FOUR, rl.KEY_FIVE)) if rl.is_key_pressed(k)), None),
            }
            if rl.is_key_pressed(rl.KEY_LEFT_BRACKET):
                sim.clock.shift(-1.0)
            if rl.is_key_pressed(rl.KEY_RIGHT_BRACKET):
                sim.clock.shift(1.0)
            if rl.is_key_pressed(rl.KEY_T):
                lst = places.list
                if lst:
                    step = -1 if (rl.is_key_down(rl.KEY_LEFT_SHIFT) or rl.is_key_down(rl.KEY_RIGHT_SHIFT)) else 1
                    tp_idx = (tp_idx + step) % len(lst)
                    sim.teleport(lst[tp_idx][1], lst[tp_idx][2])
                    snap = True
            if rl.is_key_pressed(rl.KEY_N):
                aud.muted = not aud.muted
                if aud.muted:
                    for nm in set(aud._cur) | aud._mplay:
                        aud.loop(nm, 0.0)
            enter_pressed = rl.is_key_pressed(rl.KEY_F) or rl.is_key_pressed(rl.KEY_ENTER)
            if (rl.is_key_pressed(rl.KEY_ENTER) or rl.is_key_pressed(rl.KEY_KP_ENTER)) and getattr(sim, "compounds", None) is not None and sim.compounds.bust_screen > 0.0:
                sim.compounds.bust_screen = 0.0
                enter_pressed = False
            if rl.is_key_pressed(rl.KEY_TAB) and (rl.is_key_down(rl.KEY_LEFT_ALT) or rl.is_key_down(rl.KEY_RIGHT_ALT)):
                log("[window] Alt+Tab reached the game (Windows did not switch) - minimising the window")
                rl.minimize_window()
            if rl.is_key_pressed(rl.KEY_M):
                show_map = not show_map
                aud.play("map_paper", 0.5)
            if rl.is_key_pressed(rl.KEY_F3):
                show_dbg = not show_dbg
            if rl.is_key_pressed(rl.KEY_F9) and cfg.get("debug") and not sim.client:        # debug: a road-marking crew next to the player
                fx9, fy9 = sim.focus()[:2]
                cv9 = sim.crews.spawn_near(fx9, fy9)
                hud.set_banner("Екипа за патни ознаки" if cv9 else "Нема соодветна улица во близина", 1.5)
            if rl.is_key_pressed(rl.KEY_F11):
                set_borderless(not is_borderless())
            if (rl.is_key_pressed(rl.KEY_ESCAPE) and not insp.esc_used) or want_menu:
                monuments.reset(aud)
                want_menu = False
                if show_map:
                    show_map = False
                else:
                    rl.enable_cursor()
                    mouse_grab = False
                    res_ = menu_mod.run(cfg, apply_cfg, True, aud=aud, save_fn=lambda n_: savegame.save(sim, cfg, n_),
                                        music=radio_view if sim.mode == "car" and not chase_music.mix else None,
                                        game_ctx={"sim": sim}, chase_music=chase_music)
                    dt_smooth = None
                    hitch_t0 = time.perf_counter()
                    frame_ms.clear()
                    fps_acc.update(t=hitch_t0, n=0, ms={}, cm=time.thread_time(), cp=time.process_time(), cpus=set())
                    if res_ == "quit":
                        break
                    if res_ == "mainmenu" or res_.startswith("load"):
                        # Start every session through the same world, lobby and character setup.
                        restart_menu = ["--load-slot", res_[4:]] if res_.startswith("load") else ["--return-title"]
                        break
            if rl.is_key_pressed(rl.KEY_R) and sim.mode == "car":
                p = world.nearest_drive_point(sim.car.x, sim.car.y)
                if p:
                    sim.car.x, sim.car.y, sim.car.h = p
                    sim.car.vx = sim.car.vy = 0.0
                    popups.add(TXT("main.0041"), p[0], p[1], 3, 2)
            if not show_map:
                user_zoom = max(0.35, min(2.4, user_zoom * (1.12 ** rl.get_mouse_wheel_move())))
        inp_last.clear()
        inp_last.update(inp)
        if not a.test and hud.act is not None and hud.act[0] == "toggle_map":
            hud.act = None
            show_map = not show_map
            aud.play("map_paper", 0.5)
        if show_map and not a.test:
            hud.debug = bool(cfg.get("debug"))
            pick = hud.act
            hud.act = None
            if pick is not None and pick[0] == "close":
                show_map = False
            elif pick is not None and hud.debug:
                sim.teleport(pick[1], pick[2])
                show_map = False
                snap = True
        sf_due_ = False
        if a.test:
            pt_ = os.environ.get("SK242_TEST_POI")
            if pt_ and frame == int(pt_) and sim.walker is not None and pois.cells:
                q_ = next(iter(next(iter(pois.cells.values()))))
                sim.walker.x, sim.walker.y, sim.walker.az = q_[0] + 3.0, q_[1], None
            if pt_ and frame == int(pt_) + int(os.environ.get("SK242_TEST_POI_BUY", "3")):
                inp["buy"] = 0
        photo = (not sim.kit and selection == "camera") or (not wheel_frame and rl.is_key_pressed(rl.KEY_P))
        if sim.mode == "foot" and (photo or (a.test and frame == int(os.environ.get("SK242_TEST_SELFIE", "-1")))) and not pois.busy:
            if selfie.start(sim, characters.LIKOVI[getattr(sim, "lik", 0) % len(characters.LIKOVI)][0],
                            lambda l_, x_, y_: say(l_, x_, y_, hero_who(), True)):
                pois.sup_until = t_game + selfie_mod.DUR + 4.0
        indoor_ = sim.mode == "foot" and sim.walker is not None and getattr(sim.walker, "indoor", None) is not None
        roof_ = sim.mode == "foot" and sim.walker is not None and sim.walker.roof is not None      # the same in the open Ultra hall
        interior_car_ = cockpit_mod.available_car(sim)
        if view_mode == cockpit_mod.INSIDE and interior_car_ is None:
            view_mode = cockpit_mod.CHASE
        controls_view = focused_now and not wheel_frame and not selfie.active and not show_map and not a.test and not insp.active and encounter_menu is None
        if controls_view and rl.is_key_pressed(rl.KEY_C):
            view_mode = cockpit_mod.next_view(view_mode, interior_car_ is not None)
            selfie.look_yaw = selfie.look_pitch = mouse_steer = 0.0
        if controls_view and interior_car_ is not None:
            signal_ = int(rl.is_key_pressed(rl.KEY_X)) - int(rl.is_key_pressed(rl.KEY_Z))
            if signal_:
                interior_car_.manual_indicator = 0 if interior_car_.manual_indicator == signal_ else signal_
                interior_car_.indicator = interior_car_.manual_indicator
            if rl.is_key_pressed(rl.KEY_J):
                interior_car_.headlights = False if interior_car_.headlights is True else None if interior_car_.headlights is False else True
        if interior_car_ is not None and view_mode != cockpit_mod.INSIDE:
            cockpit_mod.cockpit_art.prefetch(interior_car_.kind)
        cockpit.select(interior_car_ if view_mode == cockpit_mod.INSIDE else None)
        night.own = interior_car_ if view_mode == cockpit_mod.INSIDE else None
        passenger_ = getattr(sim.riding, "pid", None) is not None
        grab_ = controls_view and (passenger_ or cockpit.car is not None or (
            (view_mode == cockpit_mod.CHASE or indoor_ or roof_) and cfg["mouse_mode"] != 0
            and (sim.walker is not None if sim.mode == "foot" else sim.mode == "car")))
        dont_jump_mouse = grab_ and not mouse_grab
        if grab_ != mouse_grab:                               # street view on foot: the mouse is captured and turns the avatar
            (rl.disable_cursor if grab_ else rl.enable_cursor)()
            mouse_grab = grab_
        if cfg["mouse_mode"] != 2 or not grab_ or cockpit.car is not None:
            selfie.look_yaw = selfie.look_pitch = 0.0
        if grab_ and passenger_:
            inp["aim_dx"] = 0.0 if dont_jump_mouse else rl.get_mouse_delta().x * 0.004 * cfg["mouse_sens"]
            inp["attack"] = inp.get("attack") or rl.is_mouse_button_down(rl.MOUSE_BUTTON_LEFT)
        elif grab_ and cockpit.car is not None:
            dx_ = 0.0 if dont_jump_mouse else rl.get_mouse_delta().x
            cockpit.look(dx_ * 0.0035 * cfg["mouse_sens"], dt, rl.is_mouse_button_pressed(rl.MOUSE_BUTTON_MIDDLE))
        elif cockpit.car is not None and test_cockpit == "left":
            cockpit.look(-cockpit_mod.LOOK_LIMIT, dt)
        elif grab_ and cfg["mouse_mode"] == 2:                  # free-look: the mouse only orbits the camera, keys do all the moving
            md_ = rl.get_mouse_delta()
            selfie.look_yaw = (getattr(selfie, "look_yaw", 0.0) + md_.x * 0.004 * cfg["mouse_sens"] + math.pi) % math.tau - math.pi
            selfie.look_pitch = max(-1.0, min(1.2, getattr(selfie, "look_pitch", 0.0) + md_.y * 0.003 * cfg["mouse_sens"]))
            if sim.mode != "car":
                inp["attack"] = inp.get("attack") or rl.is_mouse_button_down(rl.MOUSE_BUTTON_LEFT)
        elif grab_ and sim.mode == "car":                      # the mouse steers like a wheel that slowly centres itself
            mouse_steer = max(-1.0, min(1.0, mouse_steer * max(0.0, 1.0 - 2.5 * dt) + rl.get_mouse_delta().x * 0.012 * cfg["mouse_sens"]))
            if not inp.get("steer"):
                inp["steer"] = mouse_steer
        elif grab_:
            if not inp.get("move", (0, 0))[0]:
                sim.walker.h += rl.get_mouse_delta().x * 0.003 * cfg["mouse_sens"] * (0.5 if sim.walker.weapon != "fist" else 1.0)
            inp["attack"] = inp.get("attack") or rl.is_mouse_button_down(rl.MOUSE_BUTTON_LEFT)
        if wait_release:
            wait_release = rl.is_mouse_button_down(0) or rl.is_key_down(rl.KEY_LEFT_CONTROL) or rl.is_key_down(rl.KEY_RIGHT_CONTROL)
            inp["attack"] = False
        wk_talk = sim.walker if sim.mode == "foot" else None
        if not sim.kit and binoculars and (not wk_talk or wk_talk.health <= 0 or wk_talk.weapon != "fist" or inp.get("attack") or selfie.active):
            binoculars = False
            inp["attack"] = False
        tc_ = os.environ.get("SK242_TEST_CONVO")             # developer: frame N pulls the nearest walker into a conversation, then picks answers
        if tc_ and a.test and wk_talk is not None and frame >= int(tc_):
            if encounter_menu is None and frame == int(tc_):
                p_ = min((q for q in sim.peds.list if q.mode == "walk"), key=lambda q: (q.x - wk_talk.x) ** 2 + (q.y - wk_talk.y) ** 2)
                p_.x, p_.y, p_.encounter, p_.encounter_spoke = wk_talk.x + 1.3, wk_talk.y, 9.0, True
                if not p_.convo_tree or not convo.allowed(p_.convo_tree, sim.lang):
                    p_.convo_tree = convo.pick(bible_lines.style_of(vehicles.PED_IDS[p_.arch]), rng, sim.lang)
                encounter_menu = convo.Convo(p_, p_.convo_tree, rng)
            elif (frame - int(tc_)) % 90 == 40:
                inp["buy"] = 0
        if encounter_menu is not None:                       # a conversation (convo.py / npclife.py): the pedestrian stays until the player says goodbye
            cv_ = encounter_menu
            p = cv_.ped
            if (not cv_.allowed(sim.lang) or wk_talk is None or wk_talk.health <= 0 or p not in sim.peds.list or p.mode not in ("walk", "queue")
                    or math.hypot(p.x - wk_talk.x, p.y - wk_talk.y) > 6.0):
                encounter_menu = None
            else:
                p.encounter = max(p.encounter, 2.0)
                p.encounter_spoke = True
                lang_ = sim.lang
                choice = inp.get("buy")
                if choice is None:
                    choice, convo_click = convo_click, None
                if cv_.pending is None and choice is not None:
                    line = cv_.choose(choice, sim.money, lang_)
                    if line:
                        popups.add(line, wk_talk.x, wk_talk.y, 2.4, 2.8, (160, 255, 200), 20, wk_talk, True, who=hero_who(), role="hero")
                        say_state["sup_until"] = max(say_state["sup_until"], t_game + 4.0)
                        say(line, wk_talk.x, wk_talk.y, hero_who(), True)
                        convo_due = t_game + 1.6
                elif cv_.pending is not None and t_game >= convo_due:
                    line, cash_ = cv_.answer()
                    if cash_ > 0:
                        sim.award(cash_, p.x, p.y, kind="convo")
                    elif cash_ < 0:
                        sim.money += cash_
                    sim.ev("shout", text=line, x=p.x, y=p.y, who=vehicles.ped_who(p), convo=True)
                    if cv_.ended:
                        if getattr(cv_, "handoff_to_convo", False):
                            if not p.convo_tree or not convo.allowed(p.convo_tree, sim.lang):
                                p.convo_tree = convo.pick(bible_lines.style_of(vehicles.PED_IDS[p.arch]), rng, sim.lang)
                            encounter_menu = convo.Convo(p, p.convo_tree, rng)
                        else:
                            encounter_menu = None
                            p.encounter = 0.0
                            p.encounter_cd = 30.0
                            if cv_.fight:
                                if vehicles.FIGHT[p.arch][0] > 16:
                                    p.mode, p.t, p.atk_cd, p.far_t = "fight", 14.0, 0.4, 0.0
                                else:
                                    p.mode, p.t = "flee", 6.0
                inp["buy"] = None
                if enter_pressed:
                    enter_pressed = False
        busy_ = guard.run("poi", pois.update, dt, sim, t_game, inp.get("buy"),
                          lambda l_, x_, y_: say(l_, x_, y_, hero_who(), True), popups) or selfie.active
        busy_ = busy_ or wheel_frame or encounter_menu is not None
        if busy_:                                            # inside a shop / posing: the controls are off
            inp["move"], inp["attack"], inp["buy"], inp["jump"] = (0, 0), False, None, False
            inp["throttle"] = inp["steer"] = 0
            enter_pressed = False
        if selfie.active:
            sf_due_ = selfie.advance(dt)
        if sim.flock:
            sim.flock.update(sim, dt, sim.mode == "foot" and not (
                busy_ or show_map or insp.active or sim.missions.active or sim.missions.modal or a.test or sim.walker.health <= 0
                or sim.wanted.level or getattr(sim.walker, "indoor", None) is not None or sim.train_ride is not None or sim.jack is not None or sim.esc is not None))
            if sim.flock.offer and focused_now and rl.is_key_pressed(rl.KEY_B):
                try:
                    sim.pigeon = pigeon_begin(sim.flock.code, sim.flock.offer)
                    mouse_grab = True
                except Exception:  # noqa: BLE001 - the city goes on without it
                    log("[pigeon] " + traceback.format_exc())
                    sim.walker.hidden = False
                    hud.set_banner("Мини-играта не можеше да се вчита.", 4.)
                sim.flock.offer = None
                rl.poll_input_events()
                continue
        if (enter_pressed and sim.mowing and sim.mowing.offer and sim.mode == "foot"
                and not (show_map or insp.active or sim.missions.active or sim.missions.modal)):
            sim.mowing.take_over(sim)
            rl.poll_input_events()
            continue
        if enter_pressed and gtc.door_key(sim):
            pass                                             # Enter / F at a GTC door: through it
        elif enter_pressed and escride.start(sim):
            pass                                             # F at a fire escape: the ride starts (or stops)
        elif enter_pressed and coins.take(sim):
            pass                                             # F in the fountain: the coins within reach
        elif enter_pressed and not show_map and not insp.active and sim.missions.interact(sim):
            if sim.missions.modal is not None:
                font.clear_latch()
                rl.poll_input_events()
                continue
        elif enter_pressed and wk_talk is not None and not sim.client:
            nearby = [p for p in sim.peds.list if p.mode == "walk" and p.encounter > 0 and p.encounter_spoke
                      and math.hypot(p.x - wk_talk.x, p.y - wk_talk.y) < 3.5]
            if nearby:
                p_ = min(nearby, key=lambda p: (p.x - wk_talk.x) ** 2 + (p.y - wk_talk.y) ** 2)
                nl_ = getattr(sim, "npc_life", None)
                if nl_ is not None and p_.pid in nl_.life_openers:
                    nl_.life_openers.discard(p_.pid)
                    encounter_menu = nl_.start_chat(p_)
                else:
                    if not p_.convo_tree or not convo.allowed(p_.convo_tree, sim.lang):
                        p_.convo_tree = convo.pick(bible_lines.style_of(vehicles.PED_IDS[p_.arch]), rng, sim.lang)
                    encounter_menu = convo.Convo(p_, p_.convo_tree, rng)
            else:
                guard.run("enter", sim.try_enter)
                nl_ = getattr(sim, "npc_life", None)
                if (nl_ is not None and sim.mode == "foot" and sim.train_ride is None and getattr(sim, "jack", None) is None):
                    talkable = [p for p in sim.peds.list if p.mode in ("walk", "queue") and p.work_role is None
                                and math.hypot(p.x - wk_talk.x, p.y - wk_talk.y) < 3.5]
                    if talkable:
                        p_ = min(talkable, key=lambda p: (p.x - wk_talk.x) ** 2 + (p.y - wk_talk.y) ** 2)
                        encounter_menu = nl_.start_chat(p_)
                        sim.ev("shout", text=encounter_menu.text, x=p_.x, y=p_.y, who=vehicles.ped_who(p_), convo=True)
        elif enter_pressed:
            if sim.mode == "car":
                sim.exit_car()
            else:
                guard.run("enter", sim.try_enter)
        # ------------------------------------------------ simulation
        if (sim.missions.enabled and sim.missions.active and not show_map and not busy_
                and not insp.active and not a.test and rl.is_key_pressed(rl.KEY_K)):
            sim.missions.review()
            font.clear_latch()
            rl.poll_input_events()
            continue
        sim.map_wp = hud.wp
        if (not show_map and not busy_ and not insp.active and not a.test
                and sim.mission_gps.can_use(sim) and rl.is_key_pressed(rl.KEY_G)):
            gps_on_ = sim.mission_gps.toggle(sim)
            hud.set_banner("GPS навигација: ВКЛУЧЕНА [G]" if gps_on_ else "GPS навигација: ИСКЛУЧЕНА [G]", 2.5)
        m_wants = sim.missions.wants_action_keys()
        mission_shoot = m_wants and (bool(inp.get("jump")) or rl.is_key_pressed(rl.KEY_SPACE))
        mission_hold = bool(sim.missions.active_minigame()) and rl.is_key_down(rl.KEY_SPACE)
        mission_toggle = -1
        if sim.missions.active_minigame():
            if rl.is_key_pressed(rl.KEY_ONE):
                mission_toggle = 0
            elif rl.is_key_pressed(rl.KEY_TWO):
                mission_toggle = 1
            elif rl.is_key_pressed(rl.KEY_THREE):
                mission_toggle = 2
        mission_pass = bool(sim.missions.meter()) and rl.is_key_pressed(rl.KEY_E)
        if m_wants:
            inp["jump"] = False
        if sim.kit:
            kit = sim.kit
            if kit.key and wk_talk and wk_talk.weapon == "fist":
                attack = inp.get("attack", False)
                inp["attack"] = False
            else:
                attack = False
            if not (busy_ or show_map or insp.active or m_wants or enter_pressed or (sim.compounds and sim.compounds.bust)):
                count = len(kit.owned)
                message = kit.update(sim, dt, attack)
                if message:
                    hud.set_banner(message, 1.6)
                if len(kit.owned) > count:
                    aud.play("weapon_pickup", .7, 1.1)
            if wk_talk:
                wk_talk.umbrella = kit.key == "umbrella" and kit.on
            binoculars = kit.key == "binoculars" and kit.on
        if insp.active:
            pass                                                    # F8: the simulation stands still while we look at it
        elif guard.run("sim", sim.update, dt, inp, 2) is None and "sim" in guard.disabled:
            hud.set_banner(TXT("main.0042"), 4)
        if sim.fishing and (sim.mode != "foot" or not sim.walker or sim.walker.health <= 0
                            or sim.riding or indoor_ or sim.wanted and sim.wanted.level
                            or math.hypot(sim.walker.x-sim.fishing.seat.x, sim.walker.y-sim.fishing.seat.z) > .85):
            sim.fishing.close()
            sim.fishing = None
            wait_release = True
        if sim.mowing:
            outside = (not show_map and not busy_ and not insp.active and not selfie.active and not indoor_
                       and not sim.missions.active and not encounter_menu and (not a.test or fishing_test) and not sim.riding and not sim.train_ride)
            available = (outside and sim.walker and not getattr(sim.walker, "hidden", False) and sim.walker.health > 0)
            sim.mowing.update(sim, dt, aud, say, available)
            free = not (wheel_frame or sim.mowing.active or want_menu or sim.missions.modal
                        or getattr(sim, "jack", None) or (sim.compounds and sim.compounds.bust))
            sim.ajvar.update(sim, dt, available and free, say)
            sim.rap.update(sim, dt, outside and free and (available or sim.mode == "car"),
                           0 if aud.muted else aud.master*aud.bus["sfx"])
            local_offer = None
            if outside and free and (available or sim.mode == "car") and not sim.ajvar.offer and not sim.stations.manual:
                local_offer = activity_sites.offer(sim, wx.rain)
                if local_offer and (rl.is_key_pressed(rl.KEY_U) or (fishing_test and frame >= 3)):
                    local_request = local_offer
        guard.run("terraces", cafes.update, sim, dt)
        afloat.crews = mpg is None
        guard.run("riverlife", afloat.update, sim, dt)
        guard.run("wishes", coins.update, sim, dt, not (show_map or busy_ or insp.active or sim.missions.modal or sim.missions.meter()),
                  rl.is_key_pressed(rl.KEY_E))
        guard.run("mall", malls.update, sim, dt)
        if not insp.active:
            guard.run("side quests", sim.missions.update, sim, dt, mission_shoot,
                      mission_hold, mission_toggle, mission_pass)
            guard.run("mission gps", sim.mission_gps.update, sim, dt)
        indoor_ = sim.mode == "foot" and sim.walker is not None and getattr(sim.walker, "indoor", None) is not None
        roof_ = sim.mode == "foot" and sim.walker is not None and sim.walker.roof is not None      # the same in the open Ultra hall
        if mpg is not None:
            if mpg.ses.voice is not None:
                mpg.ses.voice.ptt = lobby_mod.ptt_held(cfg)
            guard.run("mp", mpg.update, dt)
            guard.run("mp chime", mpg.ses.chime, aud)
            if mpg.ses.net is not None:
                guard.run("mp flush", mpg.ses.net.flush_relay)      # this frame's relayed packets go out now, not next frame
        guard.run("events", handle_events)
        if frame & 1 == 0:
            guard.run("effects", effects, dt * 2.0)
            guard.run("exhaust", exhaust, dt * 2.0)
        lights.update(dt)
        if getattr(world, "shedding", None):                # leaves leave the crown organically, in step with the shaking branches
            now_s = time.monotonic()
            for sx_, sy_, sp_, _v, _yw, sc_, t0_, hh_, rr_, col_, _tint in world.shedding.values():
                prog = (now_s - t0_) / world.SHED_T
                if prog < 1.0 and math.hypot(sx_ - sim.focus()[0], sy_ - sim.focus()[1]) < 120:
                    ncut = max(1, int(round(130 * dt / world.SHED_T)))
                    particles.leaf_burst(sx_, sy_, col_, ncut, (1.05 - prog * 0.95) * hh_ * sc_, rr_ * sc_ * 0.78, (0.4, 2.6), (-0.9, 0.9), species=sp_)
            for k_ in world.shed_done():
                streamer.tree_changed(*k_)
        particles.update(dt)
        popups.update(dt)
        gains.update(dt)
        sim.money_pulse = gains.pulse
        hud.update(dt)
        if sim.mode == "car" and sim.car is not None and sim.car.kind in vehicles.FLY and sim.car.health < 35.0:
            shake = max(shake, (35.0 - sim.car.health) * 0.04)
        shake *= math.exp(-6 * dt)
        tip_t -= dt
        if tip_t < 0:
            tip_t = 40.0
            fx0, fy0, _, _ = sim.focus()
            popups.add(rng.choice(slang.TIPS), fx0, fy0, 7.0, 6.0, (200, 230, 255), 20)
        mission_tip_t -= dt
        if mission_tip_t <= 0.0 and not a.test:
            freeroam_ = (sim.missions.enabled and sim.missions.active is None and sim.missions.modal is None
                         and not show_map and not indoor_ and not selfie.active and encounter_menu is None
                         and sim.missions.nearest_offer(sim.focus()[:2]) is not None)
            if freeroam_ and hud.banner[1] <= 0.0:
                hud.set_banner("Следи ги стрелките во слободно возење за да избереш мисија", 5.5)
                mission_tip_t = rng.uniform(65.0, 95.0)    # never more than once a minute
            elif freeroam_:
                mission_tip_t = 5.0
            else:
                mission_tip_t = 15.0
        # ------------------------------------------------ audio, speech, tooltips, clock banners
        fx, fy, fvx, fvy = sim.focus()
        if cockpit.car is not None and cockpit_mod.available_car(sim) is not cockpit.car:
            cockpit.select(None)
            view_mode = cockpit_mod.CHASE
        guard.run("places", handle_places, fx, fy)
        guard.run("audio", handle_audio, fx, fy)
        guard.run("chase music", chase_music.update, dt, sim.wanted, cfg["vol_chase"], enabled=not aud.muted)
        radio_gain = max(0.0, 1.0 - 2.0 * chase_music.mix)
        car_radio.volume = cfg["vol_radio"] * radio_gain
        radio_controls_ok = radio_gain == 1.0 and not a.test and not busy_ and encounter_menu is None and not pois.busy
        if sim.mode == "car" and sim.car is not None:
            radio_station_key_ok = radio_controls_ok and not sim.stations.prompt
        else:
            radio_controls_ok = radio_station_key_ok = False
        if radio_station_key_ok:
            for i_, k_ in enumerate((rl.KEY_ONE, rl.KEY_TWO, rl.KEY_THREE, rl.KEY_FOUR, rl.KEY_FIVE)):
                if rl.is_key_pressed(k_):
                    banner_ = car_radio.select(i_)
                    if banner_:
                        hud.set_banner(banner_, 2.0)
                        if sim.mode == "car":
                            sim.car.radio_pick = (car_radio.sel,)      # an explicit choice sticks to this vehicle
                        radio_view.poke()
                    break
        shifted_ = rl.is_key_down(rl.KEY_LEFT_SHIFT) or rl.is_key_down(rl.KEY_RIGHT_SHIFT)
        if radio_controls_ok and shifted_:
            for k_, d_ in ((rl.KEY_PERIOD, 1), (rl.KEY_COMMA, -1)):        # Shift + . / , types > / <: next / previous track
                if rl.is_key_pressed(k_):
                    car_radio.skip(d_)
                    radio_view.poke()
                    break
        if sim.mode == "car" and sim.car is not radio_car_ and not a.test:         # got into another vehicle: its own station
            radio_car_ = sim.car
            pick_ = getattr(radio_car_, "radio_pick", None)
            if pick_ is not None:
                if pick_[0] != car_radio.sel:
                    car_radio.step((pick_[0] - car_radio.sel) % (len(car_radio.stations) + 1))
            elif radio_car_.kind in vehicles.KAFANA_KINDS:
                car_radio.tune("кафански")                  # taxis, minibuses, trucks, tractors, garbage and road-work trucks
        in_radio_ = radio_gain == 1.0 and sim.mode == "car" and car_radio.aud.ok
        hud.radio_line = car_radio.label() if in_radio_ else ""
        hud.radio_keys = car_radio.keys_line() if in_radio_ else ""
        hud.radio_logo = car_radio.logo() if in_radio_ else None
        song = guard.run("radio", car_radio.update, dt, sim.mode == "car", car_radio.volume)
        if song and in_radio_:
            hud.set_banner(TXT("main.0043") + song, 2.0)
        aud.cabin = sim.mode == "car"                            # inside a car: the world is muffled, your radio plays clearly
        guard.run("cabin", cabin_music.update, dt, sim.traffic.cars, fx, fy, not aud.muted and sim.mode != "car", cfg["vol_radio"] * radio_gain)
        poll_speech()
        aud.drain_speech()
        aud.reap()
        who_, loud_ = aud.voice_level(time.perf_counter())       # moves the speaker's mouth
        sim.hero_voice = loud_ if who_ == hero_who() else 0.0
        sim.ped_voice = (vehicles.PED_NAMES.index(who_.split("#")[0]), loud_) if who_ and "#" in who_ else None
        cur_speaking = (who_, loud_)
        ph_ = sim.clock.phase()
        if ph_ != last_phase:
            if last_phase is not None:
                if ph_ in ("rush_am", "rush_pm"):
                    hud.set_banner(rng.choice(slang.RUSH), 3.0)
                elif ph_ == "night":
                    hud.set_banner(rng.choice(slang.NIGHT), 3.0)
            last_phase = ph_
        # ------------------------------------------------ camera
        if snap:                                   # teleported: jump the camera instead of flying across the city
            snap = False
            cam_x, cam_y = fx, fy
            cam_vx, cam_vy = fvx, fvy
            cam_tx = cam_ty = None
            cam_h = None
        else:
            kv = -math.expm1(-10.0 * dt)
            cam_vx += (fvx - cam_vx) * kv
            cam_vy += (fvy - cam_vy) * kv
        speed = math.hypot(cam_vx, cam_vy)
        if sim.mode == "car":
            tgt_ppm = (sw / 100.0) * (10.5 - 2.3 * min(speed / 32.0, 1.0)) / 10.5 * user_zoom * cfg["zoom_car"]   # zoom 1 = 100 m of ground across the frame (sw = the frame buffer width, not the window)
            if sim.car is not None and sim.car.kind in vehicles.FLY:
                tgt_ppm *= 0.7                                   # the helicopter is big and fast: see more round it
        else:
            tgt_ppm = (sw / 60.0) * user_zoom * cfg["zoom_walk"]                                                 # zoom 1 = 60 m across
        tgt_ppm = max(tgt_ppm, (0.97 if sim.mode == "car" else 3.64) / 0.6)     # the farthest zoom-out is 60% of what it was (ppm floor = old floor / 0.6)
        tgt_ppm = max(tgt_ppm, sw / actors.MINIMAP_SPAN)       # never see more ground than the minimap shows (cars and walkers behind it are gone)
        ppm += (tgt_ppm - ppm) * (-math.expm1(-2.5 * dt))
        sim.view_r = max(150.0, min(300.0, 1250.0 / max(ppm, 1.0) + 60.0))      # parked cars are placed this far round the camera
        lookahead = 0.45 if sim.mode == "car" else 0.15
        if insp.active:
            pdx_, pdy_ = insp.pan(dt, ppm)
            cam_x, cam_y = cam_x + pdx_, cam_y + pdy_
            cam_tx = cam_ty = None
        else:
            tx, ty = fx + cam_vx * lookahead, fy + cam_vy * lookahead
            if cam_tx is None:
                cam_tx, cam_ty = tx, ty
            elif dt > 1e-6:
                # Exact continuous-time follow of a moving target: steady-state lag is independent of dt (no car-vs-camera jitter when frame time varies)
                k = -math.expm1(-6.0 * dt)
                c_vel = 1.0 - k / (6.0 * dt)
                cam_x += (cam_tx - cam_x) * k + (tx - cam_tx) * c_vel
                cam_y += (cam_ty - cam_y) * k + (ty - cam_ty) * c_vel
                cam_tx, cam_ty = tx, ty
        if sim.mode == "car":
            foc_h = sim.car.az if sim.car.az is not None else world.ground_y(fx, fy)
        else:
            foc_h = sim.walker.az if (sim.walker is not None and sim.walker.az is not None) else world.ground_y(fx, fy)
        cam_h = foc_h if cam_h is None else cam_h + (foc_h - cam_h) * (-math.expm1(-4.0 * dt))
        jx, jy = random.uniform(-shake, shake) * cfg["shake"], random.uniform(-shake, shake) * cfg["shake"]
        sf_on = selfie.active and sim.walker is not None
        cp_on = cockpit.car is not None and not sf_on
        binoculars = binoculars and sim.mode == "foot" and sim.walker is not None
        taking_photo = sim.kit and sim.kit.key == "camera" and sim.mode == "foot"
        ch_on = (view_mode == cockpit_mod.CHASE or indoor_ or roof_ or binoculars or taking_photo) and not sf_on and (sim.walker if sim.mode != "car" else sim.car) is not None
        street_on = ch_on or cp_on or sim.fishing is not None
        renderer.heli_view = bool(street_on and sim.mode == "car" and sim.car.kind in vehicles.FLY)
        detail_radius = 225.0 if renderer.heli_view else selfie_mod.VIEW
        cx_, cz_ = cam_x + jx, cam_y + jy
        snapped = cfg["scale"] == 0 and not sf_on and not street_on and not indoor_
        if snapped:                                # pixelated view: the camera moves in whole buffer pixels (the image never gets resampled),
            kx_ = ppm / math.sqrt(1.0 + TILT ** 2)             # buffer pixels per metre of ground at the focus, along x and along z
            kz_ = ppm / (1.0 + TILT ** 2)                      # (the rest of the move is a sub-pixel shift of the finished frame)
            cx_s, cz_s = round(cx_ * kx_) / kx_, round(cz_ * kz_) / kz_
            present.set_shift((cx_s - cx_) * kx_, (cz_s - cz_) * kz_)
            cx_, cz_ = cx_s, cz_s
        cam, Hc, rect = renderer.camera(cx_, cz_, ppm, sw, sh, cam_h)
        tun_ = False
        if not sf_on and not street_on:                # down in a covered underpass: the top view blends into a low 3rd-person view
            o_ = sim.car if sim.mode == "car" else sim.walker
            if o_ is not None:
                cam_t = selfie.tunnel_cam(cam, o_, world, dt)
                if cam_t is not cam:
                    cam, Hc, tun_ = cam_t, 0.0, True
                    f_ = selfie_mod.VIEW
                    rect = (min(rect[0], o_.x - f_), min(rect[1], o_.y - f_), max(rect[2], o_.x + f_), max(rect[3], o_.y + f_))
        if sim.fishing:
            seat = sim.fishing.seat
            if (focused_now or fishing_test) and not sim.fishing.leave:
                seat.update(dt, sim.fishing.state == "aim")
            cam, rect = seat.camera(selfie_mod.VIEW)
            Hc = 0.0
        elif sf_on:
            cam, rect = selfie.camera(sim, world)
            Hc = 0.0
        elif ch_on:
            cam, rect = selfie.chase(sim, world, dt)
            if binoculars or taking_photo:
                wk = sim.walker
                eye = (wk.az if wk.az is not None else world.ground_y(wk.x, wk.y)) + 1.62
                heading = wk.h + getattr(selfie, "look_yaw", 0.)
                dx, dz = math.cos(heading), math.sin(heading)
                cam.position = rl.Vector3(wk.x+.35*dx, eye, wk.y+.35*dz)
                cam.target = rl.Vector3(wk.x+12*dx, eye-12*getattr(selfie, "look_pitch", 0.), wk.y+12*dz)
                cam.fovy = 18. if binoculars else 55.
            Hc = 0.0
        elif cp_on:
            cam = cockpit.camera(world, cfg.get("cockpit_zoom", 1.0), dt)
            r_ = detail_radius * 1.35
            rect = fx - r_, fy - r_, fx + r_, fy + r_
            Hc = 0.0
        gaze = street_on and focused_now and not (show_map or wheel_frame or insp.active or pois.busy or want_menu)
        monuments.tick(dt, cam if gaze else None, aud, npc_callouts_suppressed(), sim.wanted and sim.wanted.level)
        sf_on = sf_on or street_on or tun_
        insp.sample(sim, t_game)
        if insp.active:
            insp.collect(sim, cam, sw, sh)
            insp.handle_click(sim, sw, sh, t_game)
        if cfg["scale"] == 0 and sf_on and not cp_on:  # driver's eye and dashboard must stay aligned
            cam, shf_ = present_mod.snap_cam(cam, sw, sh)
            present.set_shift(*shf_)
        near_sv = 0.1
        if sf_on:                    # the street views' near plane: as far out as the avatar allows (0.1 m gave ~10 cm depth steps at 400 m: walls flickered)
            o_ = sim.car if sim.mode == "car" and sim.car is not None else sim.walker
            if o_ is not None:
                near_sv = min(0.5, max(0.1, 0.3 * math.sqrt((cam.position.x - o_.x) ** 2 + (cam.position.z - o_.y) ** 2 + (cam.position.y - cam_h - 1.0) ** 2)))
        if cp_on or sim.fishing:
            near_sv = 0.13
        elif renderer.heli_view and ch_on:
            near_sv = selfie_mod.flight_near(world,cam,sw/max(1,sh),near_sv)
        sim.view_rect = (rect[0] - 20, rect[1] - 20, rect[2] + 20, rect[3] + 20)      # actors off this ground rectangle step at a third of the rate (street, chase and helicopter views too: their rectangle is the streamed ring, so far cars in view are not stepped at 20 Hz)
        if sf_on:
            cfx_, cfz_ = cam.target.x - cam.position.x, cam.target.z - cam.position.z
            cfl_ = math.hypot(cfx_, cfz_) or 1.0
            sim.cam_fwd = (cfx_ / cfl_, cfz_ / cfl_)
        else:
            sim.cam_fwd = None
        sim.shoot_rect = None if sf_on else (rect[0], rect[1], rect[2], rect[3])      # police fire only from inside this (actors.on_camera)
        popups.street = street_on
        # ------------------------------------------------ streaming
        lod = ppm >= LOD_PPM
        lite_ = ()
        av_ = sim.car if sim.mode == "car" else sim.walker
        if streamer.building_stream:
            streamer.building_stream.camera(cam, sh)
        if a.test and ch_on:
            av_ = getattr(sim, "bench_eye", av_)
        streamer.focus = (av_.x, av_.y) if av_ is not None else None      # tree detail by distance from the avatar, in every view
        streamer.eye_height = max(0., cam.position.y - world.ground_y(fx, fy)) if renderer.heli_view else 0.
        if street_on:                              # street view: chunks out to 1.35x the full-detail radius, FarView takes over beyond
            o_ = av_
            far_, near_ = detail_radius * 1.35, detail_radius
            wanted = ring_want(o_.x, o_.y, far_, near_, cam_=None if cp_on else cam)[0]      # all in full quality at once: no second load when they come close
            if last_stream_eye:
                x0,z0,t0 = last_stream_eye
                elapsed = t_game-t0
                moved = math.hypot(o_.x-x0,o_.y-z0)
                if 0.001 < elapsed < .25 and 6*elapsed < moved < 140*elapsed:
                    if moved > 18*elapsed:
                        fast_until = t_game + .5
                    lead = min(2.,S/moved*elapsed)/elapsed
                    dx,dz = (o_.x-x0)*lead,(o_.y-z0)*lead
                    # Preserve the visible prefix. Rank only the outer prefetch ring
                    # by distance to the predicted eye, including driving backwards.
                    near_keys, ahead = [], []
                    for k in wanted:
                        x, z = (k[0]+.5)*S-o_.x, (k[1]+.5)*S-o_.y
                        gap = math.hypot(max(0,abs(x)-S*.5), max(0,abs(z)-S*.5))
                        if gap <= far_+8:
                            near_keys.append(k)
                        elif (cp_on or moved <= 18*elapsed or x*dx + z*dz >= 0
                              or x*cfx_ + z*cfz_ >= 0):
                            ahead.append(((x-dx)**2 + (z-dz)**2, k))
                    wanted = near_keys + [k for _, k in sorted(ahead)]
            last_stream_eye = (o_.x,o_.y,t_game)
            lod = True
            renderer.view_far = 4650.0 if renderer.heli_view else (1000.0 if sim.clock.dark > 0.15 else 850.0)
            renderer.far_sprite = 900.0 if renderer.heli_view else 420.0
            renderer.far_keys = (o_.x, o_.y)
        else:
            renderer.view_far, renderer.far_keys = 0.0, None
            wanted = want_list(cam_x, cam_y, ppm, sw, sh, S) if lod else []
        # Move the existing cross-fades inward gradually during fast travel.
        # The driven vehicle always keeps its own model and steering.
        fast_view = street_on and t_game < fast_until
        traffic_lod += ((.65 if fast_view else 1.) - traffic_lod) * -math.expm1(-3.*dt)
        renderer.LOD_PX = type(renderer).LOD_PX / traffic_lod
        renderer.HIGH_PX = type(renderer).HIGH_PX / traffic_lod
        if a.test:
            guard.run("stream", streamer.update, wanted, lod, 2.5, lite_)
        renderer.actor_frame = guard.run("actor_bounds", frame_native.actor_view, sim)
        wx.update(dt, int(cfg.get("weather", 1)), cfg.time_mult, sim.clock.dark)
        if lod:
            torch = sim.kit and sim.kit.key == "torch" and sim.kit.on
            guard.run("nightprep", night.prepare_with_torch if torch else night.prepare, cam, rect, ppm, sim, sim.clock.dark, sh, sf_on)
            # Keep mesh transfers moving during flight. Throttle only the
            # offscreen capture passes that compete with the main GPU scene.
            if not indoor_:
                if fast_view and frame % 6:
                    if getattr(renderer, "farview", None) and renderer.farview.skyline:
                        guard.run("farprep", renderer.farview.advance)
                else:
                    guard.run("farprep", renderer.prepare_far, cam, Hc)
            guard.run("sun", sunshadow.update, sim.clock.hour, (rect[0] + rect[2]) / 2, (rect[1] + rect[3]) / 2, sim.clock.dark, wx.cloud, renderer, sim)
            renderer.sun = sunshadow.L
            renderer.sun_k = sunshadow.strength / 0.92
        gl3d.set_wet_glints(cfg.get("wet_glints", True))
        selfie.day = sim.clock.day
        guard.run("gloss", gl3d.gloss_frame, cam.position, sim.clock.hour, sim.clock.dark, renderer.sun, cfg.get("car_gloss", 1), cfg.get("car_gloss_k", 1.0), sim.clock.day)
        carwear.set_strength(cfg.get("car_wear_k", 0.2))
        if getattr(sim, "peds", None) is not None:
            sim.peds.raining = (not indoor_) and (wx.rain > 0.15)
        wx.advance_thunder(dt)
        th_ = wx.pop_thunder()
        if th_ is not None and not indoor_:
            tdx_, tdy_, tdist_ = th_
            aud.at("thunder", fx + tdx_, fy + tdy_, min(1.0, 1.15 - tdist_ / 360.0), rng.uniform(0.84, 1.12), "ambient", maxd=500.0, ref=120.0)
            if tdist_ < 95.0:
                shake = max(shake, 0.25 * (1.0 - tdist_ / 95.0))
        _smog_3d = (smog.density(sim.clock.hour, min(1.0, sim.clock.traffic * (0.5 + 0.5 * cfg.get("pollution", 1.0))))
                    * cfg.get("smog_level", 1.0)) if (cfg.get("smog", 1) and not indoor_) else 0.0
        guard.run("weather", gl3d.weather_frame, cam.position, wx.wetness, wx.rain, sim.clock.dark, t_game, renderer.sun, _smog_3d, sim.clock.hour, wx.cloud,
                  cfg.get("haze_k", 1.0), cfg.get("haze_g", 1.0), cfg.get("ambient_k", 1.0), sim.clock.day,
                  particles.fire_lights(sim.bodies, cam.position, t_game))
        guard.run("river", vardar.update, cam, dt, t_game, afloat.probes)
        guard.run("rainwater", runoff.pools.update, world, cam.position.x, cam.position.z, dt, wx.rain, wx.wetness)
        if not (indoor_ or roof_) and wx.wetness > 0.05:
            guard.run("spray", spray, dt, cam_x, cam_y)
        worst_bake = max(worst_bake, streamer.bake_ms)
        if mpg is not None:                                     # face heads render into their own targets: outside the frame's target, which end_texture_mode would unbind
            guard.run("faces", faces.draw, sim, cam, sw, sh, cfg, dt, "pre")
            if getattr(renderer, "_clip", None):                  # the heads set their own clip planes: give back the world's
                rl.rl_set_clip_planes(*renderer._clip)
        # ------------------------------------------------ draw
        rl.begin_drawing()
        dof_on = bool(cfg.get("dof")) and sf_on and not cp_on   # the driver needs a sharp view of the road
        cp_covered = cp_on and selfie.tunnel(world, sim.car)[0] > 0.2
        cp_sun = None
        if cp_on:
            renderer.indoor = None
            guard.run("mirrors", cockpit.mirror_pass, renderer, sim, selfie, night, wx, t_game, frame_start)
            guard.run("cockpit_arms", cockpit.arms_pass, sim, t_game, dt, sh)
            if getattr(renderer, "_clip", None):
                rl.rl_set_clip_planes(*renderer._clip)
            cp_sun = cockpit.sun(cam, world, sim.clock.hour, wx, sw, sh, occluded=cp_covered, flight=renderer.heli_view)
        key = (cam.projection, cp_on, sf_on, indoor_, sim.mode, bool(cp_covered) if cp_on else False)
        city = None if indoor_ or cp_covered or not street_on else renderer.farview
        present.reflections.prepare(cam, key, city, sim.clock.dark)
        present.begin(True)
        renderer.opaque_depth = (present.depth,present.rt.texture.width,present.rt.texture.height) if sf_on else None
        if gl3d.geometry.ACTIVE:
            gl3d.geometry.ACTIVE.begin(present.rt.texture.height if sf_on else sh)
        renderer.facade_jitter = present.facade_offset() if sf_on and cfg["aa"] else None
        try:
            rl.clear_background(rl.Color(26, 28, 32, 255))
            renderer.indoor = gtc if indoor_ else None           # in the mall: its hall instead of the city around
            if indoor_:
                guard.run("render", renderer.draw, cam, Hc, rect, 26.0, sim, particles, t_game, True, near_sv, True)
            elif sf_on:
                guard.run("render", renderer.draw, cam, Hc, rect, 26.0, sim, particles, t_game, True, near_sv, True,
                          sim.car if cp_on else None)
                if (present.rt.texture.width, present.rt.texture.height) != (sw, sh):
                    rl.rl_set_matrix_projection(rl.matrix_ortho(0., sw, sh, 0., 0., 1.))
                sf_hy = selfie.sky(cam, sim.clock.dark, sim.clock.hour, t_game, sw, sh, wx.cloud, wx.rain, depth_test=True)
                if cp_sun is None and not cp_on:
                    walker = sim.walker if sim.mode == "foot" else None
                    guard.run("sun_flare", lambda: cockpit.outside_flare(sw, sh, cockpit.sun(
                        cam, world, sim.clock.hour, wx, sw, sh, walker=walker, flight=renderer.heli_view)))
            else:
                guard.run("render", renderer.draw, cam, Hc, rect, ppm, sim, particles, t_game)
            if sim.fishing:
                sim.fishing.seat.draw(sim.clock.dark)
            if dof_on:
                o_ = sim.car if sim.mode == "car" and sim.car is not None else sim.walker
                if o_ is not None and cfg.get("dof_k", 1.0) > 0.0:
                    present.set_dof(cfg.get("dof_k", 1.0), math.dist((cam.position.x, cam.position.y, cam.position.z), (o_.x, foc_h, o_.y)),
                                    *renderer._clip, cfg.get("dof_g", 0.4),
                                    max(1.5, vehicles.HALF_L[o_.kind] + 0.8) if o_ is sim.car else 1.5,
                                    fovy=cam.fovy if cam.projection == rl.CAMERA_PERSPECTIVE else None)
            if lod and not indoor_:
                night.footprints = getattr(renderer, "footprints", ())
                guard.run("night", night.draw, cam, rect, ppm, sim, sim.clock.dark, t_game, sw, sh, sf_on, renderer.frustum)
                if sim.clock.dark > 0.06:
                    guard.run("beacons", night.draw_aviation_beacons, cam, t_game, sim.clock.dark)
            if not indoor_ and sim.services.jobs:
                guard.run("hoses", particles.hoses, sim.services.jobs, getattr(renderer, "_hose_hands", {}), t_game, dt, sim.clock.dark)
            if not indoor_:
                guard.run("wishes", coins.draw, cam, t_game, sim.clock.dark)
                guard.run("river flecks", vardar.draw, cam, sim.clock.dark)
                guard.run("river mist", afloat.haze, sim, cam, sim.clock.dark, sim.clock.day)
                guard.run("fountains", renderer.draw_fountains, cam, rect, sim.clock.dark, t_game)
                guard.run("runoff", renderer.draw_runoff, cam, rect, sim.clock.dark, t_game)
            if particles.p or particles.jets:
                guard.run("particles", particles.draw, cam, sim.clock.dark)
            if gtc.walk_in:
                guard.run("escalators", gtc.draw, cam)
            if not indoor_:
                guard.run("rainbow", weather_mod.draw_rainbow, cam, sim.clock.hour, sim.clock.dark,
                          wx.rain, wx.cloud, wx.wetness)
            if cfg.get("smog", 1) and not sf_on:
                guard.run("smog", smog.draw, cam, cam_x, cam_y, ppm, sw, sh, sim.clock.hour, t_game,
                          min(1.0, sim.clock.traffic * (0.5 + 0.5 * cfg.get("pollution", 1.0))), cfg.get("smog_level", 1.0), world.ground_y(cam_x, cam_y))
            if cfg.get("smog", 1) and not sf_on:
                guard.run("dust", sim.works.draw_dust, cam, cam_x, cam_y, sw, sh, t_game, world.ground_y(cam_x, cam_y), ppm)
            if not (indoor_ or roof_) and (wx.cloud > 0.02 or wx.rain > 0.02):
                guard.run("lightning", weather_mod.draw_lightning, cam, wx, fx, fy, world.ground_y, sw, sh, sim.clock.dark)
                guard.run("rain", weather_mod.draw_rain, sw, sh, t_game, wx.rain, wx.cloud, sim.clock.dark, cam, world.ground_y)
                weather_mod.draw_flash(sw, sh, wx.flash, sim.clock.dark)
            actor_ = sim.car if sim.mode == "car" else sim.walker
            effects_ = False
            if actor_ is not None and not selfie.active and not show_map:
                # SKY_FS starts its violet twilight belt when (elevation + 0.02) * 1.6 falls below 0.30.
                neon_ = (sim.adrenaline_active or present.fade) and sun_at(sim.clock.hour)[1] < 0.30 / 1.6 - 0.02
                effects_ = present.player_effects(actor_, sim.mode == "foot", not sf_on, sim.adrenaline_active,
                                                  neon_, cfg["health_prism"], t_game, cam, dt,
                                                  searching=getattr(sim.wanted, "state", None) == "search")
            if hasattr(renderer, "view_projection"):
                direction = rl.vector3_normalize(rl.vector3_subtract(cam.target, cam.position))
                present.camera = (renderer.view_projection, renderer._clip, cam.projection == rl.CAMERA_ORTHOGRAPHIC,
                                  rl.Vector3(cam.position.x, cam.position.y, cam.position.z), direction, key,
                                  sim.clock.dark, wx.rain)
            present.ui_layer()
            if indoor_:
                guard.run("mall_labels", gtc.labels, cam, sw, sh)
            guard.run("popups", popups.draw, cam, (sim.car.x, sim.car.y) if street_on and sim.mode == "car" else None, cur_speaking)
            guard.run("gains", gains.draw, cam, (sw - 230, 26))
            guard.run("players", draw_players, sim, cam, sw, sh)
            guard.run("copglow", wantedhud.draw_glow, cop_glows, cam, sw, sh, t_game)
            if mpg is not None:
                guard.run("faces", faces.draw, sim, cam, sw, sh, cfg, dt, "blit")
                guard.run("voicehud", lobby_mod.draw_voice_hud, mpg.ses, sw, sh, 20 + faces.reserve(cfg, 1 + len(sim.mp_view["players"]) if sim.mp_view else 0))
            guard.run("waypoint", draw_waypoint, hud, sim, cam, sw, sh)
            if sim.missions.enabled and not indoor_ and not selfie.active and not show_map:
                if sim.missions.active is not None:
                    guard.run("mission arrow", draw_waypoint, hud, sim, cam, sw, sh, True)
                else:
                    guard.run("freeroam mission arrow", draw_waypoint, hud, sim, cam, sw, sh, False, True)
                guard.run("mission markers", mission_view.world_icons, sim.missions, sim, cam, sw, sh, t_game)
            guard.run("escapes", draw_escape_markers, sim, cam, sw, sh)
            guard.run("wash markers", carwash.markers, sim, cam, sw, sh)
            if sim.mowing:
                sim.mowing.prompt(sw, sh)
                sim.ajvar.prompt(world, cam, sw, sh)
                if local_offer:
                    activity_sites.prompt(local_offer[0], sw, sh)
            guard.run("gate pins", draw_gate_markers, sim, cam, sw, sh, poi_mod.REACH)
            guard.run("mall_doors", gtc.markers, sim, cam, sw, sh)
            if lod and ppm > 4.0 and flags["labels"] and not sf_on:
                guard.run("labels", draw_labels, labels, cam, fx, fy, sw, sh)
            prompt = ""
            prompt_big = False
            hud.prompt_dim = False
            if sim.mode == "foot" and sim.walker and sim.walker.health > 0:
                for b in sim.bodies:
                    if b.alive and (actors.reach(b, fx, fy) < 2.5 if vehicles.HALF_L[b.kind] > 3.5 else math.hypot(b.x - fx, b.y - fy) < 4.0):
                        prompt = (TXT("main.0044") + f'{b.name}') + (TXT("main.0045") if b.parked_idx is not None else "")
                        hud.prompt_dim = bool(getattr(b, "locked", False))       # a БТР the crew keeps shut: same tooltip, greyed out
                        break
                else:
                    for c in sim.traffic.cars:
                        if (actors.reach(c, fx, fy) if vehicles.HALF_L[c.kind] > 3.5 else math.hypot(c.x - fx, c.y - fy)) < 3.4:
                            prompt = (TXT("main.0046") + f'{vehicles.NAMES[c.kind]})')
                            break
            elif sim.mode == "car" and sim.car.speed < 2.0:
                prompt = TXT("main.0047")
            if sim.stations.prompt and sim.mode == "car":
                prompt = sim.stations.prompt
            if sim.esc_prompt:
                prompt = sim.esc_prompt
            if (encounter_menu is None and wk_talk is not None and not sim.client
                    and any(p.mode == "walk" and p.encounter > 0 and p.encounter_spoke
                            and math.hypot(p.x - wk_talk.x, p.y - wk_talk.y) < 3.5 for p in sim.peds.list)):
                prompt = TXT("encounter.0023")
                prompt_big = True
            elif (not prompt and encounter_menu is None and wk_talk is not None and not sim.client
                    and any(p.mode in ("walk", "queue") and p.work_role is None
                            and math.hypot(p.x - wk_talk.x, p.y - wk_talk.y) < 3.5 for p in sim.peds.list)):
                prompt = "[F] Разговарај"
            elif not prompt:
                prompt = coins.hint
            if sim.mode == "foot" and sim.walker and sim.walker.health <= 0 and sim.walker.cause != "fight":
                prompt = TXT("main.0048")
            elif not busy_ and not show_map and sim.missions.enabled and (mission_prompt := sim.missions.prompt(sim)):
                prompt, prompt_big, hud.prompt_dim = mission_prompt, True, False
            pending = sum(1 for k_ in wanted[:30] if k_ not in streamer.ground)
            present.ui_layer()                          # from here on the HUD: its own layer, never shifted
            if cp_on and cockpit.dash is not None:
                guard.run("cockpit", cockpit.draw, sw, sh, sim.clock, wx, t_game, dt, cp_sun, cp_covered,
                          inp.get("handbrake", False), cfg.get("car_wear_k", 0.2))
            if sf_on and selfie.active:
                selfie.overlay(sw, sh)
            elif encounter_menu is None:
                pois.draw(sim, sw, sh)
            if encounter_menu is not None and not selfie.active:
                convo_click = convo.draw(encounter_menu, sw, sh, sim.money, sim.lang, vehicles.PED_NAMES[encounter_menu.ped.arch],
                                         encounter_menu.pending is not None)
            guard.run("inspect", insp.draw, sim, cam, sw, sh, t_game)
            monuments.draw(sw, sh)
            if (cfg["walk_crosshair"] and gaze and ch_on and not (binoculars or taking_photo or busy_)
                    and sim.mode == "foot" and sim.walker.health > 0 and sim.train_ride is None
                    and sim.jack is None and sim.esc is None):
                active = monuments.target is not None or walk_crosshair.interactive(sim, cam, pois, gtc, prompt)
                walk_crosshair.draw(cfg["walk_crosshair"], sw, sh, active, monuments.stare_progress)
            if not selfie.active and not wheel_frame:   # the chase view keeps the HUD, so M opens the map there too
                guard.run("hud", hud.draw, sim, sw, sh, show_map, prompt, (len(wanted[:30]) - pending, len(wanted[:30])) if wanted else None,
                          ppm, prompt_big, cockpit.gps(sw, sh) if cp_on and cockpit.dash is not None else None)
            if not selfie.active and in_radio_ and sim.car is not None:
                radio_view.widget(keys=False, station_keys=False)
            if sim.flock and not selfie.active and not wheel_frame:
                guard.run("pigeon invite", sim.flock.draw, sw, sh, t_game)
            vs_ = spk.status()
            if vs_:
                font.draw_text(TXT("main.0049") + vs_, 96, 62, 16, rl.Color(255, 220, 150, 220))
            if cfg["show_fps"] and not selfie.active and not test_cockpit:
                import hudkit as _hk
                _hm = _hk.get_style()["mode"]
                fps_text = f"{rl.get_fps()} FPS"
                fp_w = font.measure_text(fps_text, 16, True) + 18
                fp_x = (sw - fp_w) // 2
                fp_y = 60 if _hm == "sports" else (48 if _hm == "tactical" else 10)
                _hk.panel(fp_x, fp_y, fp_w, 28, 0.85, 0.35)
                font.draw_text(fps_text, fp_x + 9, fp_y + 5, 16, _hk.get_style()["accent2"], True)
            if show_dbg:
                font.draw_text(f"{rl.get_fps()} fps  {dt_real * 1000:.1f} ms | ground {renderer.drawn_chunks}/{len(streamer.ground)} "
                             f"meshes {renderer.drawn_meshes}/{len(streamer.meshes)} baked {streamer.baked} (last {streamer.bake_ms:.0f} ms) "
                             f"| cars {len(sim.traffic.cars)} bodies {len(sim.bodies)} peds {len(sim.peds.list)} "
                             f"parts {len(particles.p)} | ppm {ppm:.1f} err {sum(guard.errors.values())}", 96, 10, 16, rl.Color(255, 255, 255, 255))
            if not a.test and not wheel_frame:                 # mouse buttons: options menu and exit, layout-aware and auto-sized
                import hudkit as _hk
                _hm = _hk.get_style()["mode"]
                lbl_menu = TXT("main.0052")
                lbl_exit = TXT("font.0005")
                w_exit = font.button_width(lbl_exit, 18, min_w=112, pad=30)
                w_menu = font.button_width(lbl_menu, 18, min_w=124, pad=30)
                right_reserve = 0 if _hm in ("sports", "phone", "retro") else (238 if _hm == "tactical" else 264)
                x_exit = sw - 16 - right_reserve - w_exit
                x_menu = x_exit - 8 - w_menu
                hit_menu, _ = _hk.top_button(lbl_menu, x_menu, 12, 34, 18, min_w=124)
                if hit_menu:
                    want_menu = True
                hit_exit, _ = _hk.top_button(lbl_exit, x_exit, 12, 34, 18, min_w=112)
                if hit_exit:
                    present.pending_quit = True
                if not busy_ and not insp.active:
                    m_rev_, m_gps_ = mission_view.hud(
                        sim.missions, sw, sh, x_menu - 152, show_map,
                        sim.mission_gps.can_use(sim), sim.mission_gps.active, sim=sim,
                    )
                    if m_rev_:
                        sim.missions.review()
                    if m_gps_:
                        gps_on_ = sim.mission_gps.toggle(sim)
                        hud.set_banner("GPS навигација: ВКЛУЧЕНА [G]" if gps_on_ else "GPS навигација: ИСКЛУЧЕНА [G]", 2.5)
                    elif not show_map and sim.map_wp is not None and sim.mission_gps.can_use(sim) and (not sim.missions.enabled or sim.missions.active is None):
                        lbl_gps = "GPS: ВКЛ  [G]" if sim.mission_gps.active else "GPS рута  [G]"
                        w_gps = font.button_width(lbl_gps, 18, min_w=132)
                        hit_gps, _ = _hk.top_button(lbl_gps, x_menu - 8 - w_gps, 12, 34, 18, min_w=132)
                        if hit_gps:
                            gps_on_ = sim.mission_gps.toggle(sim)
                            hud.set_banner("GPS навигација: ВКЛУЧЕНА [G]" if gps_on_ else "GPS навигација: ИСКЛУЧЕНА [G]", 2.5)
            if sim.kit and not wheel_frame and not (selfie.active or show_map or busy_ or insp.active):
                sim.kit.overlay(sw, sh)
            if wheel is not None or sim.fishing:
                rl.rl_draw_render_batch_active()
                rl.clear_background(rl.BLANK)
                if wheel is not None:
                    wheel.draw(sim, sw, sh, wheel_icons)
        finally:
            present.soft_focus = wheel is not None
            present.set_dark(sim.clock.dark)
            present.end(cfg["scale"] == 0, cfg["aa"] >= 2)
            if sim.fishing:
                present_mod.off()
                game = sim.fishing
                game.hour, game.rain = sim.clock.hour, wx.rain
                active = False
                ui = sandbox_manager.Canvas()
                rl.begin_mode_2d(ui.camera)
                try:
                    active = game.frame(ui, min(dt, .075) if focused_now or fishing_test else 0.)
                except Exception:
                    log("[fishing] " + traceback.format_exc())
                finally:
                    rl.end_mode_2d()
                if not active:
                    game.close()
                    sim.fishing = None
                    font.clear_latch()
                    wait_release = True
            if mpg is not None:
                guard.run("faces check", faces.verify, present.dest, sw, sh)
            if _shot_at and _shot_path and time.monotonic() - _t_run0 > _shot_at:     # developer: the composed window frame, once
                _shot_at = 0.0
                try:
                    _im = rl.load_image_from_screen()
                    rl.export_image(_im, _shot_path)
                    rl.unload_image(_im)
                    log(f"[mp-dev] screenshot saved: {_shot_path}")
                except Exception:  # noqa: BLE001
                    log("[mp-dev] screenshot failed:\n" + traceback.format_exc())
            insp.end_of_frame_shot()
            if sim.kit and sim.kit.photo:
                sim.kit.photo = False
                hud.set_banner(fieldgear.save_photo(present.resolved or present.rt.texture, selfie.root), 2.)
            if sf_due_:
                selfie.take(present.resolved or present.rt.texture)         # the world is in the offscreen buffer; the window framebuffer reads black
            t_sw = time.perf_counter()
            rl.end_drawing()
        ft_hist.append(dt_real)
        if not a.test and len(ft_hist) > 120:
            del ft_hist[:-60]
        t_now = time.perf_counter()
        swap_ms = (t_now - t_sw) * 1000
        if not a.test and not show_map and not want_menu and not present_mod.pending_quit:
            stream_ms = max(2.0, min(4.0, (1 / 60 - (t_sw - frame_start)) * 1000))      # never starve: on long frames this fell to 0.5 ms and approaching chunks (and their tree upgrades) crawled in
            ui_input = rl.is_mouse_button_pressed(rl.MOUSE_BUTTON_LEFT) or any(
                rl.is_key_pressed(key) for key in (rl.KEY_ESCAPE, rl.KEY_M, rl.KEY_L, rl.KEY_F11))
            if not ui_input and (stream_ms > 0.0 or t_now - last_stream >= 0.1):
                guard.run("stream", streamer.update, wanted, lod, max(0.5, stream_ms), lite_)
                last_stream = t_now
                t_now = time.perf_counter()
        if t_now - hitch_t0 > 0.1 and hitch_n < 300 and not a.test:
            hitch_n += 1
            parts = sorted(guard.ms.items(), key=lambda kv: -kv[1])[:6] + [("gc", gc_t[1] * 1000), ("swap", swap_ms)]
            log(f"[hitch] {(t_now - hitch_t0) * 1000:.0f} ms ({sim.mode}): " + ", ".join(f"{k} {v:.0f}" for k, v in parts if v >= 1.0))
        if not a.test:
            frame_ms.append((t_now - hitch_t0) * 1000)
        hitch_t0 = t_now
        if not a.test:                                     # every 5 s one [fps] line: where a slow frame really goes
            for k_, v_ in guard.ms.items():
                fps_acc["ms"][k_] = fps_acc["ms"].get(k_, 0.0) + v_
            fps_acc["n"] += 1
            fps_acc["cpus"].add(cpusched.cpu_now())
            if t_now - fps_acc["t"] >= 5.0:
                n_, wall_ = fps_acc["n"], t_now - fps_acc["t"]
                cpu_m, cpu_p = time.thread_time(), time.process_time()
                tp_ = getattr(sim, "tproc", None)
                top_ = sorted(fps_acc["ms"].items(), key=lambda kv: -kv[1])[:8]
                frame_ms.sort()
                log(f"[pacing] p95 {frame_ms[int(0.95 * n_)]:.1f} ms, p99 {frame_ms[int(0.99 * n_)]:.1f} ms, "
                    f"over 50 ms {sum(v > 50 for v in frame_ms)}, over 100 ms {sum(v > 100 for v in frame_ms)}")
                frame_ms.clear()
                log(f"[fps] {n_ / wall_:.1f} fps, {wall_ * 1000 / n_:.1f} ms/frame; main thread CPU {(cpu_m - fps_acc['cm']) * 1000 / n_:.1f} ms/frame, "
                    f"whole process {(cpu_p - fps_acc['cp']) / wall_:.2f} cores, {threading.active_count()} threads; "
                    f"timed parts {sum(fps_acc['ms'].values()) / n_:.1f} ms: " + ", ".join(f"{k} {v / n_:.1f}" for k, v in top_)
                    + (f"; traffic worker {tp_.ms:.1f} ms, waited {tp_.wait_ms:.1f} ms" if tp_ is not None and tp_.ok else "; traffic in-process")
                    + f"; cars {len(sim.traffic.cars)} peds {len(sim.peds.list)} bodies {len(sim.bodies)}"
                    + f"; frame thread on CPUs {sorted(fps_acc['cpus'])}")
                fps_acc.update(t=t_now, n=0, ms={}, cm=cpu_m, cp=cpu_p, cpus=set())
        guard.ms.clear()
        gc_t[1] = 0.0
        if adaptive and len(ft_hist) >= 60:                # normal gameplay or explicit adaptive benchmark
            avg_ = sum(ft_hist[-60:]) / 60.0
            if avg_ > 1 / 57:                              # aim for 60 fps: thin the crowds step by step until the frame fits
                auto_q = max(0.45, auto_q - 0.004)
            elif avg_ < 1 / 66:
                auto_q = min(1.0, auto_q + 0.002)
            if not a.test and os.environ.get("SK242_VSYNC") != "0" and t_now - vs_t > 5.0:      # adaptive vsync: off if clearly below refresh rate, back on once safely above it
                mon_hz = rl.get_monitor_refresh_rate(rl.get_current_monitor()) or 60
                on_hz = min(mon_hz * 1.10, 138.0)
                if vs_on and avg_ > 1.0 / (mon_hz * 0.83):
                    vs_on, vs_t = False, t_now
                    rl.clear_window_state(rl.FLAG_VSYNC_HINT)
                    log(f"[vsync] off ({avg_ * 1000:.1f} ms/frame, {mon_hz} Hz)")
                elif not vs_on and avg_ < 1.0 / on_hz:
                    vs_on, vs_t = True, t_now
                    rl.set_window_state(rl.FLAG_VSYNC_HINT)
                    log(f"[vsync] on ({avg_ * 1000:.1f} ms/frame, {mon_hz} Hz)")
            sim.dens_traffic, sim.dens_peds = cfg.traffic_mult * auto_q, cfg.ped_mult
            renderer.ped_quality = auto_q
            sim.speech_q = auto_q
        boom_ = int(os.environ.get("SK242_TEST_BOOM", "-1"))
        if a.test and boom_ > 0 and frame == boom_:       # test hook: blow something up in front of the camera, shots follow
            particles.explosion(cam_x, cam_y)
            for _ in range(6):
                particles.fire(cam_x + rng.uniform(-2, 2), cam_y + rng.uniform(-2, 2), 2, 0.9, 1.0)
        if a.test and a.shot and (frame in (_SHOT_FRAMES or (5, 90, 200, 258, 266, 274, 306, 345, 800, 900, 930, a.test - 1)) or (boom_ > 0 and frame - boom_ in (4, 12, 24, 45, 90))):
            img = rl.load_image_from_screen()
            rl.export_image(img, f"{a.shot}_{frame}.png")
            rl.unload_image(img)
        if a.test and frame >= a.test:
            break
    if mpg is not None:
        mpg.ses.leave()
    for p_ in RADIO_PROC:
        if p_.poll() is None:
            p_.kill()
    modelpool.stop()
    if sim.tproc is not None:
        sim.tproc.stop()
    # Hand off after stopping child processes. Let the OS reclaim the old
    # graphics context so native teardown cannot prevent the next session.
    if restart_menu is not None:
        if a.world:
            restart_menu.extend(["--world", a.world])
        elif a.demo:
            restart_menu.append("--demo")
        if a.mute:
            restart_menu.append("--mute")
        subprocess.Popen([sys.executable, os.path.abspath(__file__), *restart_menu], cwd=ROOT)
        os._exit(0)
    rl.unload_texture(hud.layers.texture)
    for icon in wheel_icons.values():
        rl.unload_render_texture(icon)
    mission_briefing.unload()
    spk.dead = True
    if aud.dry:
        for (nm_, src_), n_ in sorted(aud.stats.items()):
            print(f"[sound-dry] {nm_:28s} {src_:22s} x{n_}")
    monuments.reset(aud)
    if aud.ok:
        chase_music.close()
        cabin_music.close()
        car_radio.close()
        aud.close()
    if a.test:
        avg = sum(ft_hist) / len(ft_hist) * 1000
        print(f"[test] frames={frame} avg_frame={avg:.2f}ms worst={max(ft_hist) * 1000:.1f}ms ground={len(streamer.ground)} "
              f"meshes={len(streamer.meshes)} baked={streamer.baked} cars={len(sim.traffic.cars)} bodies={len(sim.bodies)} "
              f"peds={len(sim.peds.list)} jobs={[(j.kind, j.state) for j in sim.services.jobs]} stats={sim.stats} errors={guard.errors} stream_errors={streamer.errors}")
        from collections import Counter
        print("[test] birds", dict(Counter((b.species, b.state) for b in sim.birds.live)))
        print(f"[test] mode={sim.mode} focus={sim.focus()[:2]} health={sim.car.health:.0f} dents={len(sim.car.dents)}")
        import collections as _c
        print(f"[test] crews: {len(sim.crews.convoys)} convoys {[(cv.state, round(cv.sp, 1), len(cv.cones), len(cv.veh)) for cv in sim.crews.convoys]} stats {sim.crews.stats} paint segments {sim.crews.n_paint} drawn {sim.crews.drawn} rect {getattr(sim, 'view_rect', None)}")
        print(f"[test] ped modes {dict(_c.Counter(p.mode for p in sim.peds.list))} queues {sum(len(q) for q in sim.transit.queue.values())} "
              f"buses {len(sim.transit.buses)} on/off {sim.transit.served} riding {sim.riding is not None} broken {len(getattr(world, 'broken', []))}")
    if sim.fishing:
        sim.fishing.close()
    if sim.mowing:
        sim.rap.close()
        sim.mowing.close()
    if wash is not None:
        wash.close()
    if gl3d.geometry.ACTIVE:
        scene = gl3d.geometry.ACTIVE
        gl3d.geometry.ACTIVE = None
        frame_native.driver.bind_geometry(None)
        scene.close()
    renderer.close_ped_models()
    if getattr(renderer, "farview", None) is not None:
        renderer.farview.close()
    if night.lm is not None:
        night.lm.close()
    for key in list(streamer._tj):
        streamer._cancel_tree(key)
    for upload in streamer.uploads.values():
        upload.cancel()
    if streamer.building_stream:
        for key in list(streamer.building_stream.fades):
            streamer.building_stream.end_fade(key)
        if streamer.building_stream.upload:
            streamer.building_stream.upload.cancel()
        streamer.building_stream.worker.shutdown(cancel_futures=True)
    streamer._prep_ex.shutdown(cancel_futures=True)
    if streamer.hierarchy:
        streamer.hierarchy.close()
    if streamer.terrain:
        streamer.terrain.shutdown(cancel_futures=True)
    if streamer.grass_stream:
        streamer.grass_stream.close()
    if getattr(sunshadow, "atlas", None) is not None:
        sunshadow.atlas.close()
    gl3d.close_lens_textures()
    binart.close()
    carwear.close()
    cockpit.close()
    if present.motion_tex is not None:
        rl.rl_unload_texture(present.motion_tex.id)
    if present.resolve is not None:
        present.resolve.close()
    if present.reflections is not None:
        present.reflections.close()
    surfacepack.close()
    rl.close_window()
    # normal exit: hard-exit so no lingering non-daemon thread or child process keeps python (and the console window) alive
    try:
        sys.stdout.flush()
        sys.stderr.flush()
    except Exception:  # noqa: BLE001
        pass
    os._exit(0)


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except BaseException:  # noqa: BLE001 - last line of defence: log, show, exit non-zero
        tb = traceback.format_exc()
        log("[fatal]\n" + tb)
        try:
            _crash_f.write("[fatal]\n" + tb)
            _crash_f.flush()
        except Exception:  # noqa: BLE001
            pass
        try:
            if rl.is_window_ready():
                fatal_screen(TXT("main.0053"), tb.strip().splitlines()[-8:] + ["", (TXT("main.0054") + f'{LOG_FILE}')], 0)
        except Exception:  # noqa: BLE001
            pass
        sys.exit(1)
