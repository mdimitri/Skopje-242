"""Loading-screen profiler: runs the real start of the game (splash, loader, everything up to the title menu) and quits there.

    .runtime\\venv\\Scripts\\python.exe tools/load_bench.py --tag before [--shots] [--show]

Silent (master volume 0, but the radio widget works as usual) and in a hidden window unless --show.  Reports the time from
process start to the menu, the [load] step times, and how alive the loading screen was: every frame over 50 ms with the
stage and the main-thread code that held it.  Output: logs/load_<tag>.json, pictures in output/load_<tag>/."""
import time
T0 = time.perf_counter()
import argparse   # noqa: E402
import collections   # noqa: E402
import json   # noqa: E402
import os   # noqa: E402
import sys   # noqa: E402
import threading   # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
ap = argparse.ArgumentParser()
ap.add_argument("--tag", required=True)
ap.add_argument("--size", default="1920x1080")
ap.add_argument("--shots", action="store_true", help="save a picture of the loading screen every second")
ap.add_argument("--show", action="store_true", help="visible window")
ap.add_argument("--prof", action="store_true", help="sample the loading threads too (who uses the time)")
ap.add_argument("--play", type=float, default=0, help="then start a new game and run it this many seconds")
ap.add_argument("game", nargs="*", help="extra game arguments after --")
a = ap.parse_args()
os.chdir(ROOT)
sys.argv = ["main.py", "--size", a.size, "--log-suffix", "loadbench"] + a.game

import gpu_choice   # noqa: E402
gpu_choice.prepare()
import pyray as rl   # noqa: E402
import fastrl   # noqa: E402,F401 - before the patches: it replaces pyray names

_open_audio = rl.init_audio_device


def _silent():
    _open_audio()
    rl.set_master_volume(0.0)
    if rl.get_master_volume() > 0.0:
        os._exit(3)


rl.init_audio_device = _silent
if not a.show:
    _scf = rl.set_config_flags
    rl.set_config_flags = lambda f: _scf(f | rl.FLAG_WINDOW_HIDDEN | rl.FLAG_WINDOW_ALWAYS_RUN | rl.FLAG_WINDOW_UNFOCUSED)

import settings as settings_mod   # noqa: E402
_sinit = settings_mod.Settings.__init__


def _settings(self, *x, **kw):
    _sinit(self, *x, **kw)
    self["fullscreen"] = False


settings_mod.Settings.__init__ = _settings
settings_mod.Settings.save = lambda self, *x, **kw: None

frames, gaps = [], []                     # frame end times; (gap ms, when, stage, main-thread code)
MAIN = threading.get_ident()
stacks = collections.deque(maxlen=4000)   # (time, main-thread stack)
prof = collections.Counter()
incl = collections.Counter()              # (stage, thread, function) -> samples with that function anywhere on the stack
stage = ["import"]


def _stack(f, n=6):
    out = []
    while f is not None and len(out) < n:
        fn = os.path.basename(f.f_code.co_filename)
        if fn not in ("load_bench.py", "threading.py"):
            out.append(f"{fn}:{f.f_lineno} {f.f_code.co_name}")
        f = f.f_back
    return out


def _sampler():
    while True:
        time.sleep(0.01)
        cur = sys._current_frames()
        f = cur.get(MAIN)
        if f is not None:
            stacks.append((time.perf_counter(), _stack(f)))
        if a.prof:
            for tid, fr in cur.items():
                if tid != threading.get_ident():
                    seen = {x.split(":")[0] + " " + x.split(" ")[1] for x in _stack(fr, 40)}
                    incl.update((stage[0], "main" if tid == MAIN else "bg", x) for x in seen)
                if tid not in (MAIN, threading.get_ident()):
                    s = _stack(fr, 4)
                    if s and not any("wait" in x or "_worker" in x for x in s[:1]):
                        prof[stage[0], " < ".join(s)] += 1


threading.Thread(target=_sampler, daemon=True).start()
_end = rl.end_drawing
shot_t = [0.0]
out_dir = os.path.join(ROOT, "output", "load_" + a.tag)
if a.shots:
    os.makedirs(out_dir, exist_ok=True)


def _end_drawing():
    t = time.perf_counter()
    if a.shots and t - shot_t[0] > 1.0:
        shot_t[0] = t
        rl.rl_draw_render_batch_active()
        img = rl.load_image_from_screen()
        rl.export_image(img, os.path.join(out_dir, f"{t - T0:05.1f}.jpg"))
        rl.unload_image(img)
    _end()
    now = time.perf_counter()
    if frames and now - frames[-1] > 0.05:
        seen = collections.Counter(" < ".join(s) for ts, s in list(stacks) if frames[-1] <= ts <= now)
        gaps.append(((now - frames[-1]) * 1000, now - T0, stage[0], [k for k, _ in seen.most_common(3)]))
    frames.append(now)


rl.end_drawing = _end_drawing

import main as M   # noqa: E402
import ui   # noqa: E402
marks = []
_begin, _finish = ui.Loader.begin, ui.Loader.finish


def begin(self, key, note=""):
    stage[0] = key
    marks.append((key, time.perf_counter() - T0))
    _begin(self, key, note)


ui.Loader.begin = begin
draws = []                                # (stage, ms inside Loader.draw)
_draw = ui.Loader.draw


def draw(self, force=False):
    t, n = time.perf_counter(), len(frames)
    _draw(self, force)
    if len(frames) > n:
        draws.append((stage[0], (time.perf_counter() - t) * 1000))


ui.Loader.draw = draw


def at_menu(*_, **__):
    total = time.perf_counter() - T0
    late = sorted(gaps, reverse=True)
    iv = [b - c for b, c in zip(frames[1:], frames)]
    res = {"total_s": round(total, 2), "first_frame_s": round(frames[0] - T0, 2), "stages": [(k, round(t, 2)) for k, t in marks],
           "frames": len(frames), "fps": round(len(iv) / sum(iv), 1), "frame_ms_p50_p90_p99": [round(1000 * sorted(iv)[int(len(iv) * q)], 1) for q in (0.5, 0.9, 0.99)],
           "frozen_s": round(sum(g[0] for g in gaps) / 1000, 2),
           "worst_ms": round(late[0][0]) if late else 0,
           "draw_ms": {s: [len(v), round(sum(v) / len(v), 1), round(max(v), 1)] for s in dict(marks)
                       if (v := [m for k, m in draws if k == s])},
           "gaps": [(round(g), round(t, 2), s, st) for g, t, s, st in late[:40]],
           "inclusive": [(n, *k) for k, n in incl.copy().most_common(400)],
           "threads": [(n, *k) for k, n in prof.copy().most_common(60)]}
    json.dump(res, open(os.path.join(ROOT, "logs", f"load_{a.tag}.json"), "w"), indent=1)
    print(json.dumps({k: v for k, v in res.items() if k not in ("gaps", "threads", "inclusive")}))
    for g in res["gaps"][:25]:
        print(f"{g[0]:6d} ms at {g[1]:6.2f} {g[2]:10s} {(g[3] or ['?'])[0]}")
    for t in res["threads"][:30]:
        print(f"{t[0] / 100:6.2f}s {t[1]:10s} {t[2]}")
    if a.play:
        import trafficproc
        end = time.perf_counter() + a.play
        step = trafficproc.TrafficProc.step
        n = [0]

        def played(self, *x, **kw):
            n[0] += 1
            if time.perf_counter() > end:
                print(f"[play] {n[0]} steps with traffic workers, still starting: {self.starting}, last game log lines:")
                print("".join(open(os.path.join(ROOT, "logs", "game_loadbench.log"), encoding="utf-8").readlines()[-6:]), flush=True)
                M.modelpool.stop()                          # (its processes outlive a hard exit)
                os._exit(0)
            return step(self, *x, **kw)
        trafficproc.TrafficProc.step = played
        return ""
    return "quit"


M.menu_mod.run = at_menu
M.main()
