"""Gate test for birds and stray dogs simulated in a traffic worker (src/critterproc.py), in real time with 2 workers.

  1. the birds get hosted, spawn and move there (some birds, some of them walking or flying, the game's Birds.update idle)
  2. a flush near birds on the ground (a shot) makes them fly within a second
  3. the player running at birds makes them take off (the worker sees the player)
  4. dogs get hosted and move; petting one (the game's pet()) makes the worker's dog sit for you; a shot scares them off
  5. a worker failure hands birds and dogs back to the game loop, which runs them on from where they are
Usage: python3 tools/test_critters.py <world> [--at=X,Y]"""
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
ap.add_argument("--at", default="-30,236")
a = ap.parse_args()
os.environ["SK242_WORKERS"] = "2"
import actors      # noqa: E402
import birds       # noqa: E402
import dogs        # noqa: E402
import signals     # noqa: E402
import trafficproc  # noqa: E402
import world as W  # noqa: E402

DT = 1.0 / 60.0
w = W.World(a.world)
sim = actors.Sim(w, random.Random(5), 110, 110)
L = signals.Signals(w)
sim.traffic.signals = sim.lights = L
sim.clock.hour = 12.0
sim.teleport(*(float(v) for v in a.at.split(",")))
if sim.mode == "car":
    sim.exit_car()
if sim.car in sim.bodies:
    sim.bodies.remove(sim.car)
sim.birds = birds.Birds(sim)
sim.dogs = dogs.Dogs(sim)
wk0 = sim.walker
for k_ in range(3):                                                  # strays right here (bins and kiosks may be far)
    sim.dogs.live.append(dogs.Dog(wk0.x + 4.0 + k_, wk0.y + 2.0 * k_, random.Random(k_), (wk0.x, wk0.y), ("test", k_, 0)))
sim.tproc = trafficproc.start(sim, w, report=print)
if sim.tproc is None or not sim.tproc.wait_ready():
    sys.exit("FAIL: no worker")
inp = {"throttle": 0, "steer": 0, "handbrake": False, "horn": False, "move": (0.0, 0.0), "run": False, "attack": False,
       "buy": None, "jump": False}
t_next = time.perf_counter()
calls = []
_ev = sim.ev


def ev(kind, **kw):
    if kind == "bird_call":
        calls.append(kw)
    return _ev(kind, **kw)


sim.ev = ev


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
bd = sim.birds
moved = set()
last = {}


def watch():
    for i, b in enumerate(bd.live):
        p = last.get(i)
        if p is not None and math.hypot(b.x - p[0], b.y - p[1]) > 0.01:
            moved.add(i)
        last[i] = (b.x, b.y)
    return False


run(40.0, watch)
states = {}
for b in bd.live:
    states[b.state] = states.get(b.state, 0) + 1
print(f"1. hosted {bd.hosted}, birds {len(bd.live)}, states {states}, moved {len(moved)}, calls {len(calls)}")
ok &= bd.hosted and len(bd.live) > 0 and len(moved) > 0
ground = [b for b in bd.live if b.state not in ("fly", "land")]
if ground:
    g = ground[0]
    bd.flush(g.x, g.y, 6.0)
    flew = run(1.0, lambda: any(b.state == "fly" and math.hypot(b.x - g.x, b.y - g.y) < 12 for b in bd.live))
    print(f"2. flush near a bird on the ground: flew {flew}")
    ok &= flew
else:
    print("2. no bird on the ground to flush: FAIL")
    ok = False
ground = [b for b in bd.live if b.state not in ("fly", "land")]
if ground:
    g = ground[0]
    wk = sim.walker
    wk.x, wk.y = g.x - 3.0, g.y                                  # step right up to it, running
    inp["move"], inp["run"] = (1.0, 0.0), True
    flew = run(1.5, lambda: any(b.state == "fly" and math.hypot(b.x - g.x, b.y - g.y) < 12 for b in bd.live))
    inp["move"], inp["run"] = (0.0, 0.0), False
    print(f"3. player runs at a bird: flew {flew}")
    ok &= flew
dg = sim.dogs
dpos = {d.did: (d.x, d.y) for d in dg.live}
run(10.0)
dmoved = sum(1 for d in dg.live if d.did in dpos and math.hypot(d.x - dpos[d.did][0], d.y - dpos[d.did][1]) > 0.05)
print(f"4a. dogs hosted {dg.hosted}, dogs {len(dg.live)}, moved {dmoved}")
ok &= dg.hosted and len(dg.live) > 0 and dmoved > 0
wk = sim.walker
q = min(dg.live, key=lambda d: (d.x - wk.x) ** 2 + (d.y - wk.y) ** 2)
wk.x, wk.y, wk.h = q.x - 1.0, q.y, 0.0
hit = dg.pettable(wk.x, wk.y, wk.h, 1.8)
if hit is not None:
    dg.pet(hit[0])
    run(0.5)
    st = next((d.state for d in dg.live if d.did == hit[0].did), None)
    print(f"4b. petted a dog: worker's state now {st}")
    ok &= st in ("pet", "idle")
else:
    print("4b. no dog in reach to pet: FAIL")
    ok = False
sim.dogs.scare(wk.x, wk.y, 30.0)
fled = run(1.0, lambda: any(d.state == "flee" for d in dg.live))
print(f"4c. shot next to the dogs: fled {fled}")
ok &= fled
n0 = len(bd.live)
sim.tproc._fail("test: worker killed")
h0 = bd.hosted or dg.hosted
pos0 = [(b.x, b.y) for b in bd.live]
dn0 = len(dg.live)
run(0.8)                                                         # before the new workers are up: the game runs them
moved_local = sum(1 for b, p in zip(bd.live, pos0) if math.hypot(b.x - p[0], b.y - p[1]) > 0.01)
run(15.0)
print(f"5. after a worker failure: hosted {h0}, birds {n0} -> {len(bd.live)}, moved in the game loop {moved_local}, dogs {dn0} -> {len(dg.live)}, "
      f"hosted again {bd.hosted and dg.hosted}")
ok &= not h0 and len(bd.live) > 0 and moved_local > 0 and bd.hosted and dg.hosted and len(dg.live) > 0
print("PASS" if ok else "FAIL")
os._exit(0 if ok else 1)
