"""Main-thread cost of every simulation system: which ones are worth their own worker process.

Runs the game's own Sim headless at one spot (player on foot on the pavement), AI cars and background walkers in their
worker processes the way the game starts them, police at --police stars, an ambulance call every 25 s and a fire call
every 40 s. Every `update` of a Sim subsystem (sim.<name>.update) and the shared body physics (drive, settle,
collide_static, collide_bodies, fly, transit.drive_body) are wrapped with a timer. Rendering (night beams, rain,
draw calls) is not part of this: see tools/perf.py on a GPU.
Usage: python3 tools/mainthread_profile.py --root <checkout> --world <dir> --osm <dir> --at=X,Y [--secs 120] [--workers 2]"""
import argparse
import collections
import json
import math
import os
import random
import sys
import time

ap = argparse.ArgumentParser()
ap.add_argument("--root", required=True)
ap.add_argument("--world", required=True)
ap.add_argument("--osm", required=True)
ap.add_argument("--at", required=True)
ap.add_argument("--secs", type=float, default=120)
ap.add_argument("--warm", type=float, default=30)
ap.add_argument("--seed", type=int, default=1)
ap.add_argument("--police", type=int, default=2)
ap.add_argument("--workers", type=int, default=2)
ap.add_argument("--hour", type=float, default=17.5)
ap.add_argument("--out", default=None)
ap.add_argument("--pace", action="store_true", help="real time (60 fps), as the game runs: the workers keep up as they would")
a = ap.parse_args()
os.environ["SK242_WORKERS"] = str(max(1, a.workers))
if a.workers == 0:
    os.environ["SK242_TRAFFIC_PROC"] = "0"
    os.environ["SK242_PED_PROC"] = "0"
sys.path.insert(0, os.path.join(os.path.abspath(a.root), "src"))
random.seed(a.seed)
import actors          # noqa: E402
import signals         # noqa: E402
import transit         # noqa: E402
import world as W      # noqa: E402

DT = 1.0 / 60.0
cx, cy = (float(v) for v in a.at.split(","))
wd = W.World(a.world)
sim = actors.Sim(wd, random.Random(a.seed), 110, 110)
lights = signals.Signals(wd)
sim.traffic.signals = sim.lights = lights
sim.transit = transit.Transit(sim, a.osm)
sim.clock.hour, sim.aggro = a.hour, 1
sim.teleport(cx, cy)
if sim.mode == "car":
    sim.exit_car()
if sim.car in sim.bodies:
    sim.bodies.remove(sim.car)
sim.tproc = None
if a.workers > 0:
    import trafficproc
    sim.tproc = trafficproc.start(sim, wd, report=print)
    if sim.tproc is None or not sim.tproc.wait_ready():
        sys.exit("worker did not start")
import kids, dogs, birds, rentals, works, crews  # noqa: E401,E402 - built the way main.py builds them
sim.kids, sim.dogs, sim.birds = kids.Kids(sim), dogs.Dogs(sim), birds.Birds(sim)
sim.rentals, sim.works, sim.crews = rentals.Rentals(sim), works.Works(sim), crews.Crews(sim)
sim.crews.enabled = lambda: True
try:
    pois = [p for p in json.load(open(os.path.join(a.osm, "map_pois.json"), encoding="utf-8")) if isinstance(p, list) and len(p) == 4]
except (OSError, ValueError):
    pois = []
sim.dogs.add_pois(pois)
try:
    import compounds
    sim.compounds = compounds.Compounds(sim, pois, a.osm)
except Exception as e:  # noqa: BLE001
    print("compounds skipped:", repr(e))
if a.police:
    import wanted as wanted_mod
    sim.wanted = wanted_mod.Wanted(sim)
wk = sim.walker
hx, hy = wk.x, wk.y
if not wd.pedestrian_ground(hx, hy):
    for r in range(1, 40):
        spot = next(((hx + r * 0.5 * math.cos(k * 0.3927), hy + r * 0.5 * math.sin(k * 0.3927)) for k in range(16)
                     if wd.pedestrian_ground(hx + r * 0.5 * math.cos(k * 0.3927), hy + r * 0.5 * math.sin(k * 0.3927))), None)
        if spot:
            hx, hy = spot
            break

acc = collections.Counter()
calls = collections.Counter()
measuring = [False]


def timed(name, fn):
    def w(*args, **kw):
        if not measuring[0]:
            return fn(*args, **kw)
        t = time.perf_counter()
        try:
            return fn(*args, **kw)
        finally:
            acc[name] += time.perf_counter() - t
            calls[name] += 1
    return w


for name, obj in list(vars(sim).items()):
    if name.startswith("_") or obj is None or isinstance(obj, (int, float, str, list, dict, tuple, set)):
        continue
    for meth in ("update", "step"):
        f = getattr(obj, meth, None)
        if callable(f) and not isinstance(obj, type):
            setattr(obj, meth, timed(f"{name}.{meth}", f))
for fn in ("drive", "settle", "collide_static", "collide_bodies", "fly", "body_pairs"):
    if hasattr(actors, fn):
        setattr(actors, fn, timed(f"physics.{fn}", getattr(actors, fn)))
if hasattr(sim.transit, "drive_body"):
    sim.transit.drive_body = timed("physics.transit.drive_body", sim.transit.drive_body)
for meth in ("_traffic_crashes", "_despawn_behind", "_dispatch"):
    if hasattr(sim, meth):
        setattr(sim, meth, timed(f"sim.{meth}", getattr(sim, meth)))
sim_update = timed("TOTAL", sim.update)

inp = {"throttle": 0, "steer": 0, "handbrake": False, "horn": False, "move": (0.0, 0.0), "run": False, "attack": False,
       "buy": None, "jump": False}
rng = random.Random(a.seed)
n = int((a.warm + a.secs) / DT)
nbod = []
busst = []
ctls = []
svst = []
polst = []
arrived = set()
whys = collections.Counter()
t0 = None
t_next = 0.0
for k in range(n):
    if k == int(a.warm / DT):
        measuring[0] = True
        t0 = time.perf_counter()
    wk.x, wk.y, wk.vx, wk.vy = hx, hy, 0.0, 0.0
    wk.health = max(wk.health, 50)
    if k % int(25 / DT) == int(5 / DT):
        cand = [p for p in sim.peds.list if p.mode == "walk" and 60 ** 2 < (p.x - hx) ** 2 + (p.y - hy) ** 2 < 150 ** 2]
        if cand:
            p = rng.choice(cand)
            p.mode, p.t, p.hp = "dead", 80.0, 0
    if k % int(40 / DT) == int(12 / DT):
        cand = [b for b in sim.bodies if b.speed < 0.2 and not b.service and b.ctl is None and not b.exploded
                and 50 ** 2 < (b.x - hx) ** 2 + (b.y - hy) ** 2 < 150 ** 2]
        if cand:
            b = rng.choice(cand)
            b.health, b.burn = 0, 1.0
    wn = getattr(sim, "wanted", None)
    if wn is not None and a.police and wn.level < a.police:
        wn.set_level(a.police)
    sim_update(DT, inp, 1)
    if a.pace:
        t_next = (t_next if k else time.perf_counter()) + DT
        if t_next > time.perf_counter():
            time.sleep(t_next - time.perf_counter())
        else:
            t_next = time.perf_counter()
    if measuring[0] and k % 60 == 0:
        nbod.append((len(sim.bodies), sum(1 for b in sim.bodies if b.ctl is not None), len(sim.peds.list)))
        bs = [bus.body for bus in sim.transit.buses]
        for u in getattr(getattr(sim, "wanted", None), "units", ()) or ():
            if u.body is not None and u.state == "drive":
                polst.append((bool(getattr(u.body, "hosted", False)), math.hypot(u.body.vx, u.body.vy)))
        for j in sim.services.jobs:
            if j.state == "work":
                arrived.add(id(j))
            if j.body is not None and j.state in ("drive", "leave"):
                svst.append((bool(getattr(j.body, "hosted", False)), math.hypot(j.body.vx, j.body.vy), j.state))
        for bus in sim.transit.buses:
            c_ = bus.body.ctl
            if c_ is not None and c_[2] and bus.wait <= 0:
                whys[getattr(bus, "why", None) if math.hypot(bus.body.x - hx, bus.body.y - hy) < 620 else "far"] += 1
            ctls.append((c_ is not None and c_[2], math.hypot(bus.body.vx, bus.body.vy), bus.wait > 0, round(math.hypot(bus.body.x - hx, bus.body.y - hy))))
        busst.append((len(bs), sum(1 for b in bs if getattr(b, "hosted", False)), sum(math.hypot(b.vx, b.vy) for b in bs)))
wall = time.perf_counter() - t0
frames = n - int(a.warm / DT)
if sim.tproc is not None:
    sim.tproc.stop()
rows = sorted(((k, v * 1000 / frames, calls[k] / frames) for k, v in acc.items()), key=lambda r: -r[1])
named = sum(v for k, v, _ in rows if k != "TOTAL" and not k.startswith("physics.transit"))
total = acc["TOTAL"] * 1000 / frames
print(f"{frames} frames, wall {wall:.1f} s, sim.update {total:.2f} ms/frame; bodies/driven/peds "
      f"{sum(b[0] for b in nbod) / len(nbod):.0f}/{sum(b[1] for b in nbod) / len(nbod):.0f}/{sum(b[2] for b in nbod) / len(nbod):.0f}")
nb = sum(r[0] for r in busst) or 1
print("bus ctl: stopped by driver %.2f, at a stop %.2f, mean dist %.0f m" % (sum(c[0] for c in ctls) / max(1, len(ctls)), sum(c[2] for c in ctls) / max(1, len(ctls)), sum(c[3] for c in ctls) / max(1, len(ctls))))
print("bus stopped because:", whys.most_common())
print("service vehicles driving: samples %d, hosted %.0f %%, mean speed %.2f m/s, calls reached %s" % (len(svst), 100 * sum(r[0] for r in svst) / max(1, len(svst)),
      sum(r[1] for r in svst) / max(1, len(svst)), len(arrived)))
print("police driving: samples %d, hosted %.0f %%, mean speed %.2f m/s" % (len(polst), 100 * sum(r[0] for r in polst) / max(1, len(polst)), sum(r[1] for r in polst) / max(1, len(polst))))
print("bus passengers on/off", sim.transit.served, "fleet", getattr(getattr(sim.tproc, "fleet", None), "stats", None))
print(f"buses {sum(r[0] for r in busst) / len(busst):.1f} on average, hosted in workers {100 * sum(r[1] for r in busst) / nb:.0f} %, mean speed {sum(r[2] for r in busst) / nb:.2f} m/s")
for k, ms, c in rows:
    print(f"  {k:34s} {ms:7.3f} ms/frame  {100 * ms / total:5.1f} %  ({c:.2f} calls/frame)")
print(f"  {'(rest of Sim.update)':34s} {total - named:7.3f} ms/frame")
if a.out:
    with open(a.out, "a") as f:
        f.write(json.dumps(dict(at=a.at, seed=a.seed, workers=a.workers, frames=frames, total_ms=round(total, 3),
                                rows={k: round(ms, 4) for k, ms, _ in rows})) + "\n")
