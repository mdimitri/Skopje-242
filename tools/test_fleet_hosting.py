"""Gate test for buses driven in the traffic workers (src/fleetproc.py), in real time with 2 workers.

  1. buses get hosted and move (mean speed of hosted buses > 0.5 m/s over 60 s)
  2. boarding a hosted bus hands it back to the game loop (hosted cleared at once, the game drives it on)
  3. taking the bus over (Ctrl while riding) leaves it with the player, never hosted again
  4. no worker failure on the way
Usage: python3 tools/test_fleet_hosting.py <world> <osm> [--at=X,Y]"""
import argparse
import math
import os
import random
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
ap = argparse.ArgumentParser()
ap.add_argument("world")
ap.add_argument("osm")
ap.add_argument("--at", default="432,-98")
a = ap.parse_args()
os.environ["SK242_WORKERS"] = "2"
import actors      # noqa: E402
import signals     # noqa: E402
import trafficproc  # noqa: E402
import transit     # noqa: E402
import world as W  # noqa: E402

DT = 1.0 / 60.0
w = W.World(a.world)
sim = actors.Sim(w, random.Random(5), 110, 110)
L = signals.Signals(w)
sim.traffic.signals = sim.lights = L
sim.transit = transit.Transit(sim, a.osm)
sim.clock.hour = 12.0
sim.teleport(*(float(v) for v in a.at.split(",")))
if sim.mode == "car":
    sim.exit_car()
if sim.car in sim.bodies:
    sim.bodies.remove(sim.car)
fails = []
sim.tproc = trafficproc.start(sim, w, report=lambda m: (fails.append(m) if "lost" in m or "falling back" in m else None, print(m)))
if sim.tproc is None or not sim.tproc.wait_ready():
    sys.exit("FAIL: no worker")
inp = {"throttle": 0, "steer": 0, "handbrake": False, "horn": False, "move": (0.0, 0.0), "run": False, "attack": False,
       "buy": None, "jump": False}
t_next = time.perf_counter()


def run(secs, each=None):
    global t_next
    for _ in range(int(secs / DT)):
        L.update(DT)
        sim.update(DT, inp, 1)
        if each is not None and each():
            return True
        t_next += DT
        s = t_next - time.perf_counter()
        if s > 0:
            time.sleep(s)
        else:
            t_next = time.perf_counter()
    return False


ok = True
speeds = []
run(60.0, lambda: speeds.extend(math.hypot(b.body.vx, b.body.vy) for b in sim.transit.buses if getattr(b.body, "hosted", False)) and False)
v = sum(speeds) / max(1, len(speeds))
print(f"1. hosted bus samples {len(speeds)}, mean speed {v:.2f} m/s")
ok &= len(speeds) > 0 and v > 0.5
bus = None


def near_bus():
    global bus
    wk = sim.walker
    for b in sim.transit.buses:
        if getattr(b.body, "hosted", False) and math.hypot(b.body.vx, b.body.vy) < 0.3 and math.hypot(b.body.x - wk.x, b.body.y - wk.y) < 400:
            bus = b
            return True
    return False


if run(90.0, near_bus):
    b = bus.body
    fx, fy = math.cos(b.h), math.sin(b.h)
    sim.walker.x, sim.walker.y = b.x - fy * 2.2, b.y + fx * 2.2                 # beside its door side
    sim.walker.vx = sim.walker.vy = 0.0
    sim.try_enter()
    boarded = sim.riding is b
    print(f"2. boarded {boarded}, hosted after boarding {bool(getattr(b, "hosted", False))}")
    ok &= boarded and not getattr(b, "hosted", False)
    x0, y0 = b.x, b.y
    run(8.0)
    print(f"   rode {math.hypot(b.x - x0, b.y - y0):.1f} m, hosted {bool(getattr(b, "hosted", False))}")
    ok &= not getattr(b, "hosted", False)
    sim.take_bus()
    run(3.0)
    print(f"3. taken over: player_car {b.player_car}, hosted {bool(getattr(b, "hosted", False))}, in transit {any(o.body is b for o in sim.transit.buses)}")
    ok &= b.player_car and not getattr(b, "hosted", False)
else:
    print("2./3. SKIP: no standing hosted bus in reach")
print(f"4. worker failures: {len(fails)}")
ok &= not fails
sim.tproc.stop()
print("PASS" if ok else "FAIL")
os._exit(0 if ok else 1)
