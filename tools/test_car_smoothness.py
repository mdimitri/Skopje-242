"""Car-motion smoothness gate: runs the real Sim with the traffic workers and measures, for every ambient car near the player, how far it moved
each frame against what its own speed says it should (fwd / (v * dt)).  Jerky traffic (cars stepped at a third rate, snapped back by the worker)
shows up as ratios far from 1 and as steps backwards.

  python3 tools/test_car_smoothness.py <world dir> [--cars 250] [--frames 900] [--workers 1]
Exit code 1 when more than 6 % of the car-frames are outside 0.5..1.5 or more than 0.5 % step backwards (cars within 380 m, view rectangle of a helicopter view)."""
import argparse
import math
import os
import random
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))      # src only: tools/stations.py would shadow src/stations.py

ap = argparse.ArgumentParser()
ap.add_argument("world")
ap.add_argument("--cars", type=int, default=250)
ap.add_argument("--frames", type=int, default=900)
ap.add_argument("--workers", type=int, default=0)
ap.add_argument("--dmax", type=float, default=380.0)
a = ap.parse_args()
if a.workers:
    os.environ["SK242_WORKERS"] = str(a.workers)

import numpy as np  # noqa: E402
import actors  # noqa: E402
import trafficproc  # noqa: E402
import world as W  # noqa: E402

w = W.World(a.world)
sim = actors.Sim(w, random.Random(5), a.cars, 60)
sim.tproc = trafficproc.start(sim, w)
if sim.tproc is None or not sim.tproc.wait_ready():
    print("FAIL: the traffic worker did not start")
    os._exit(1)
inp = {"throttle": 0.0, "steer": 0.0, "handbrake": False, "horn": False, "respawn": False, "move": (0, 0), "run": False}
prev, ratios, back = {}, [], 0
t_last = time.perf_counter()
for f in range(a.frames):
    t0 = time.perf_counter()
    dt = min(0.1, t0 - t_last) if f else 0.0166
    t_last = t0
    fx, fy = sim.focus()[:2]
    sim.view_rect = (fx - 425, fy - 425, fx + 425, fy + 425)            # what the helicopter / chase views set (main.py)
    sim.update(dt, inp, 1)
    cur = {}
    for c in sim.traffic.cars:
        if (c.x - fx) ** 2 + (c.y - fy) ** 2 <= a.dmax ** 2:
            cur[c.uid if getattr(c, "uid", None) is not None else id(c)] = (c.x, c.y, c.v, c.h)
    if f > 120:
        for k, (x, y, v, h) in cur.items():
            p = prev.get(k)
            if p and v > 3 and p[2] > 3 and dt > 0.005:
                fwd = (x - p[0]) * math.cos(h) + (y - p[1]) * math.sin(h)
                ratios.append(fwd / (v * dt))
                back += fwd < -0.02
    prev = cur
    el = time.perf_counter() - t0
    if el < 0.0166:
        time.sleep(0.0166 - el)
r = np.array(ratios)
bad, bk = float(np.mean((r < 0.5) | (r > 1.5))), back / max(1, len(r))
print(f"car-frames {len(r)}  ratio p5 {np.percentile(r, 5):.2f} p50 {np.percentile(r, 50):.2f} p95 {np.percentile(r, 95):.2f}  outside 0.5..1.5: {bad * 100:.1f} %  backwards: {bk * 100:.2f} %")
sim.tproc.stop()
ok = bad <= 0.06 and bk <= 0.005
print("PASS" if ok else "FAIL")
os._exit(0 if ok else 1)
