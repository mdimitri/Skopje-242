"""Traffic + pedestrian smoothness benchmark: the game's own Sim, optionally with the real traffic worker processes,
paced at 60 frames a second like the game, measured on what the renderer would draw near the player.

  flow      metres driven per second by the cars within VIEW m of the player (more = traffic moves)
  speed     mean speed of those cars; stand = share of car-time below 0.3 m/s
  jam30     cars that stood still for more than 30 s in view; grid60 = cars anywhere with stuck > 60 s (sampled)
  pops      frames where a car's drawn motion changes by more than 0.25 m from one frame to the next (visible stutter),
            per car-minute; tele = jumps of more than 3 m in one frame
  hpop      heading changes of more than 0.2 rad in one frame
  overlap   car/car box penetration > 0.1 m (sampled every 0.25 s)
  ped_*     the same for walkers in view; ped_stand10 = walkers standing for more than 10 s in one place
  ms_*      wall time of Sim.update (main thread) per frame

Usage: python3 tools/traffic_bench.py --root <checkout> --world <dir> --osm <dir> --at X,Y --secs 180 [--workers 2|0] [--seed 1]
The checkout's src/ is imported, so two checkouts (old / new traffic code) can be measured with one harness."""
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
ap.add_argument("--secs", type=float, default=180)
ap.add_argument("--warm", type=float, default=30)
ap.add_argument("--workers", type=int, default=2, help="0 = traffic in this process")
ap.add_argument("--seed", type=int, default=1)
ap.add_argument("--cars", type=int, default=110)
ap.add_argument("--peds", type=int, default=110)
ap.add_argument("--hour", type=float, default=17.5)
ap.add_argument("--nopace", action="store_true", help="do not sleep to 60 fps (in-process runs only)")
ap.add_argument("--trace", default=None, help="write per-frame positions of cars in view (npz) for renders")
ap.add_argument("--out", default=None)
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
import vehicles        # noqa: E402
import world as W      # noqa: E402

VIEW = 90.0
DT = 1.0 / 60.0
cx, cy = (float(v) for v in a.at.split(","))

wd = W.World(a.world)
sim = actors.Sim(wd, random.Random(a.seed), a.cars, a.peds)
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
inp = {"throttle": 0, "steer": 0, "handbrake": False, "horn": False, "move": (0.0, 0.0), "run": False, "attack": False,
       "buy": None, "jump": False}
wk = sim.walker
hx, hy = wk.x, wk.y
if hasattr(wd, "pedestrian_ground") and not wd.pedestrian_ground(hx, hy):     # leaving the car can put the player in a lane: step onto the pavement
    for r in range(1, 40):
        spot = next(((hx + r * 0.5 * math.cos(k * 0.3927), hy + r * 0.5 * math.sin(k * 0.3927)) for k in range(16)
                     if wd.pedestrian_ground(hx + r * 0.5 * math.cos(k * 0.3927), hy + r * 0.5 * math.sin(k * 0.3927))), None)
        if spot is not None:
            hx, hy = spot
            break
print(f"[bench] player stands at {hx:.1f},{hy:.1f}", flush=True)


def key(o):
    u = getattr(o, "uid", None)
    return ("u", u) if u is not None else ("i", id(o))


def box(x, y, h, hw, hl):
    c, s = math.cos(h), math.sin(h)
    return [(x + c * p - s * q, y + s * p + c * q) for p, q in ((hl, hw), (hl, -hw), (-hl, -hw), (-hl, hw))]


def pen(A, B):
    best = 1e9
    for poly in (A, B):
        for i in range(4):
            nx, ny = poly[i][1] - poly[i - 1][1], poly[i - 1][0] - poly[i][0]
            n = math.hypot(nx, ny) or 1.0
            nx, ny = nx / n, ny / n
            pa = [p[0] * nx + p[1] * ny for p in A]
            pb = [p[0] * nx + p[1] * ny for p in B]
            o = min(max(pa), max(pb)) - max(min(pa), min(pb))
            if o <= 0:
                return 0.0
            best = min(best, o)
    return best


keep = {}                       # hold every object seen, so id() keys are never reused
prev = {}                       # key -> (x, y, h, dx, dy)
pprev = {}
stand = collections.defaultdict(float)
pstand = collections.defaultdict(float)
pstand_xy = {}
jam30, pstand10 = set(), set()
grid60 = []
m = collections.Counter()
SHX = 1e9
ms = []
speeds = []
trace = []
n_frames = int((a.warm + a.secs) / DT)
t0 = time.perf_counter()
next_t = time.perf_counter()
for k in range(n_frames):
    t = k * DT
    wk.x, wk.y, wk.vx, wk.vy = hx, hy, 0.0, 0.0                    # the player stands and watches
    lights.update(DT)
    s0 = time.perf_counter()
    sim.update(DT, inp, 1)
    el = time.perf_counter() - s0
    if not a.nopace:
        next_t += DT
        slack = next_t - time.perf_counter()
        if slack > 0:
            time.sleep(slack)
        else:
            next_t = time.perf_counter()
    if t < a.warm:
        continue
    ms.append(el * 1000.0)
    cars = sim.traffic.cars
    seen = {}
    fr = []
    for c in cars:
        if (c.x - hx) ** 2 + (c.y - hy) ** 2 > VIEW * VIEW:
            continue
        kk = key(c)
        keep[kk] = c
        seen[kk] = c
        fr.append((c.x, c.y, c.h, vehicles.HALF_W[c.kind], vehicles.HALF_L[c.kind], c.ghost > 0, c.stuck, c.x - SHX))
        p = prev.get(kk)
        if p is not None:
            dx, dy = c.x - p[0], c.y - p[1]
            d = math.hypot(dx, dy)
            m["car_frames"] += 1
            m["flow_m"] += min(d, 1.0)
            speeds.append(d / DT)
            if p[3] is not None and d < 3.0:
                a_ = (d - math.hypot(p[3], p[4])) / DT / DT          # m/s2 along the path
                if abs(a_) > 4.0:
                    m["harsh"] += 1
            if d > 3.0:
                m["tele"] += 1
            elif p[3] is not None and math.hypot(dx - p[3], dy - p[4]) > 0.25:
                m["pops"] += 1
            dh = abs((c.h - p[2] + math.pi) % (2 * math.pi) - math.pi)
            if dh > 0.2 and d < 3.0:
                m["hpop"] += 1
            if d / DT < 0.3:
                stand[kk] += DT
                m["stand_frames"] += 1
                if stand[kk] > 30.0:
                    jam30.add(kk)
            else:
                stand[kk] = 0.0
            prev[kk] = (c.x, c.y, c.h, dx, dy)
        else:
            prev[kk] = (c.x, c.y, c.h, None, None)
    for kk in list(prev):
        if kk not in seen:
            del prev[kk]
    if trace is not None and a.trace:
        trace.append(fr)
    if k % 15 == 0:                                                  # overlaps 4x a second
        for i in range(len(fr)):
            for j in range(i + 1, len(fr)):
                A, B = fr[i], fr[j]
                if (A[0] - B[0]) ** 2 + (A[1] - B[1]) ** 2 > (A[4] + B[4] + 1) ** 2:
                    continue
                if pen(box(A[0], A[1], A[2], A[3], A[4]), box(B[0], B[1], B[2], B[3], B[4])) > 0.1:
                    m["overlap"] += 1
                    if A[5] or B[5]:
                        m["ov_ghost"] += 1
                    elif (A[7] < 0) != (B[7] < 0) or min(abs(A[7]), abs(B[7])) < 40:
                        m["ov_border"] += 1
                    if A[6] < 0.5 and B[6] < 0.5:
                        m["ov_moving"] += 1
    tp = sim.tproc
    SHX = float(tp.sh.edges[0]) if tp is not None and getattr(tp, "sh", None) is not None and len(tp.sh.edges) else 1e9
    if k % 300 == 0:                                                 # whole map every 5 s
        grid60.append(sum(1 for c in cars if c.stuck > 60.0))
        m["cars_total"] += len(cars)
        m["cars_samples"] += 1
    pseen = set()
    for p in sim.peds.list:
        if p.mode != "walk" or (p.x - hx) ** 2 + (p.y - hy) ** 2 > VIEW * VIEW:
            continue
        kk = ("p", p.pid) if getattr(p, "pid", None) is not None else ("pi", id(p))
        keep[kk] = p
        pseen.add(kk)
        q = pprev.get(kk)
        if q is not None:
            dx, dy = p.x - q[0], p.y - q[1]
            d = math.hypot(dx, dy)
            m["ped_frames"] += 1
            m["ped_m"] += min(d, 1.0)
            if d > 2.0:
                m["ped_tele"] += 1
            elif q[2] is not None and math.hypot(dx - q[2], dy - q[3]) > 0.08:
                m["ped_pops"] += 1
            if d / DT < 0.1:
                m["ped_stand_frames"] += 1
                pstand[kk] += DT
                ax, ay = pstand_xy.setdefault(kk, (p.x, p.y))
                if pstand[kk] > 10.0 and (p.x - ax) ** 2 + (p.y - ay) ** 2 < 4.0:
                    pstand10.add(kk)
            else:
                pstand[kk] = 0.0
                pstand_xy.pop(kk, None)
            pprev[kk] = (p.x, p.y, dx, dy)
        else:
            pprev[kk] = (p.x, p.y, None, None)
    for kk in list(pprev):
        if kk not in pseen:
            del pprev[kk]
if sim.tproc is not None:
    sim.tproc.stop()

ms.sort()
n = len(ms)
cm = m["car_frames"] * DT / 60.0 or 1e-9
pm = m["ped_frames"] * DT / 60.0 or 1e-9
r = dict(root=os.path.basename(os.path.abspath(a.root)), at=a.at, seed=a.seed, workers=a.workers, secs=a.secs,
         cars_in_view=round(m["car_frames"] / max(1, n), 1), cars_total=round(m["cars_total"] / max(1, m["cars_samples"]), 1),
         flow=round(m["flow_m"] / a.secs, 1), speed=round(sum(speeds) / max(1, len(speeds)), 2),
         stand=round(m["stand_frames"] / max(1, m["car_frames"]), 3), jam30=len(jam30),
         grid60=round(sum(grid60) / max(1, len(grid60)), 2), grid60_max=max(grid60 or [0]),
         pops=round(m["pops"] / cm, 2), harsh=round(m["harsh"] / cm, 2), tele=round(m["tele"] / cm, 3), hpop=round(m["hpop"] / cm, 2),
         overlap=m["overlap"], ov_ghost=m["ov_ghost"], ov_border=m["ov_border"], ov_moving=m["ov_moving"],
         peds_in_view=round(m["ped_frames"] / max(1, n), 1), ped_speed=round(m["ped_m"] / max(1e-9, m["ped_frames"] * DT), 2),
         ped_stand=round(m["ped_stand_frames"] / max(1, m["ped_frames"]), 3), ped_stand10=len(pstand10),
         ped_pops=round(m["ped_pops"] / pm, 2), ped_tele=round(m["ped_tele"] / pm, 3),
         ms_p50=round(ms[n // 2], 2), ms_p95=round(ms[int(n * 0.95)], 2), ms_p99=round(ms[int(n * 0.99)], 2),
         ms_max=round(ms[-1], 1), over33=sum(1 for v in ms if v > 33.3), wall=round(time.perf_counter() - t0, 1))
print(json.dumps(r), flush=True)
if a.out:
    with open(a.out, "a") as f:
        f.write(json.dumps(r) + "\n")
if a.trace:
    import pickle
    with open(a.trace, "wb") as f:
        pickle.dump(dict(at=(hx, hy), frames=trace, r=r), f)
