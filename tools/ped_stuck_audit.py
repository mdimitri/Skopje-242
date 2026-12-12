"""Headless stuck-pedestrian audit on a built world.

    python tools/ped_stuck_audit.py data/cache/w_tile [--seconds 120] [--peds 150] [--seed 1] [--cars 0]

Spawns ambient pedestrians (and optionally cars) around the world centre, steps Peds.update at 30 Hz and reports how many
walkers were "stuck": still in walk mode but moved < 0.6 m during a 6 s window.  Stuck spots are binned by cause
(next to a wall, an edge-graph corner, another person, a car, a signal wait) so fixes can be judged by the count."""
import argparse
import math
import os
import random
import sys
from collections import Counter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
import actors  # noqa: E402
from world import World  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("world")
ap.add_argument("--seconds", type=float, default=120)
ap.add_argument("--peds", type=int, default=150)
ap.add_argument("--seed", type=int, default=1)
ap.add_argument("--cars", type=int, default=0)
ap.add_argument("--window", type=float, default=6.0)
a = ap.parse_args()

w = World(a.world)
rng = random.Random(a.seed)
import signals
sim = actors.Sim(w, rng, a.cars, a.peds)
sim.traffic.signals = sim.lights = signals.Signals(w)
peds = sim.peds
fx = fy = 0.0
for _ in range(a.peds * 4):
    if len(peds.list) >= a.peds:
        break
    peds.spawn(fx, fy, 0, 300)
dt = 1 / 30
win = int(a.window / dt)
steps = int(a.seconds / dt)
mark = {}
streak = {}
stuck_ids = {}
hist = Counter()
speeds = []
ev = lambda *x, **k: None
for k in range(steps):
    sim.lights.update(dt)
    if a.cars:
        sim.traffic.update(dt, fx, fy, [], peds.list, None)
    peds.update(dt, fx, fy, [], ev)
    if k % win == 0:
        walkers = [p for p in peds.list if p.mode == "walk"]
        for p in walkers:
            if getattr(p, "signal_wait", False):
                hist["signal_wait"] += 1
                streak.pop(p.pid, None)
                continue
            m = mark.get(p.pid)
            if m and math.hypot(p.x - m[0], p.y - m[1]) < 0.6 and (k - m[2]) >= win:
                streak[p.pid] = streak.get(p.pid, 0) + 1
                if streak[p.pid] < 2:                             # one slow window is a pause (a signal, a queue); two in a row is stuck
                    continue
                key = (round(p.x), round(p.y))
                stuck_ids[p.pid] = (p.x, p.y, bool(p.walk_route), p.e, getattr(p, "walk_blocked", 0.0))
                hist["stuck"] += 1
                e = w.edges[p.e]
                tx, ty, _ = peds._place(p)
                cause = ("route" if p.walk_route else "ground" if not w.pedestrian_ground(p.x, p.y)
                         else "target_blocked" if not w.pedestrian_ground(tx, ty) else "wall" if actors.crosses_wall(w, p.x, p.y, tx, ty)
                         else "traffic" if p.traffic_stall else "other")
                hist[cause] += 1
                if cause == "other" and hist[cause] < 6:
                    near = [q for q in peds.list if q is not p and math.hypot(q.x - p.x, q.y - p.y) < 1.2]
                    print("  other:", round(p.x), round(p.y), "d to target", round(math.hypot(tx - p.x, ty - p.y), 2), "near", len(near),
                          "sv", round(p.vx, 2), round(p.vy, 2), "mode", p.mode, "bridge", e["bridge"])
        for q in walkers:
            m = mark.get(q.pid)
            if not (m and math.hypot(q.x - m[0], q.y - m[1]) < 0.6):
                streak.pop(q.pid, None)
        mark = {p.pid: (p.x, p.y, k) for p in walkers}
        hist["checks"] += len(walkers)
    if k % 30 == 0:
        speeds.extend(math.hypot(p.vx, p.vy) for p in peds.list if p.mode == "walk" and (p.vx or p.vy))
print({k: v for k, v in hist.items() if k not in ("checks", "stuck")})
print(f"walkers checked {hist['checks']}, stuck windows {hist['stuck']}, distinct stuck peds {len(stuck_ids)}")
print(f"mean moving speed {sum(speeds) / max(1, len(speeds)):.2f} m/s")
for (x, y, route, e, wb) in list(stuck_ids.values())[:15]:
    print(f"  stuck at ({x:.0f},{y:.0f}) edge {e} route={route} blocked={wb:.1f}")
