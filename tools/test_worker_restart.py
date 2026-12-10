"""Traffic worker supervision gate: kills the worker process three times mid-game; traffic must keep running in this process meanwhile, the worker must come back
each time (restart with backoff), and the cars must keep moving.

  python3 tools/test_worker_restart.py <world dir>"""
import os
import random
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))

import actors  # noqa: E402
import trafficproc  # noqa: E402
import world as W  # noqa: E402

w = W.World(sys.argv[1])
sim = actors.Sim(w, random.Random(5), 120, 40)
sim.tproc = trafficproc.start(sim, w)
if sim.tproc is None or not sim.tproc.wait_ready():
    print("FAIL: the traffic worker did not start")
    os._exit(1)
inp = {"throttle": 0.0, "steer": 0.0, "handbrake": False, "horn": False, "respawn": False, "move": (0, 0), "run": False}
tp = sim.tproc


def run(sec):
    t0 = time.time()
    while time.time() - t0 < sec:
        sim.update(0.0166, inp, 1)
        time.sleep(0.0166)


run(6)
ok = True
for k in range(3):
    tp.ws[0].proc.kill()
    run(1.0)
    moving_during = sum(1 for c in sim.traffic.cars if c.v > 1)
    t0 = time.time()
    while not tp.ok and time.time() - t0 < 90:
        run(0.5)
    run(5)
    moving_after = sum(1 for c in sim.traffic.cars if c.v > 1)
    print(f"kill {k + 1}: worker back: {tp.ok}, cars moving while it was down: {moving_during}, after: {moving_after}")
    ok = ok and tp.ok and moving_during > 10 and moving_after > 10
tp.stop()
print("PASS" if ok else "FAIL")
os._exit(0 if ok else 1)
