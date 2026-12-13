"""Frame-to-frame wobble of what the renderer draws for AI cars, with the real traffic workers at a paced frame rate.
For every car within --dmax m of the player and moving > 2 m/s it takes the second difference over three frames of
  pos   the drawn position, minus what a constant turn rate would give (cm): the eye sees this as a jolt
  lat   the part of that across the car's heading (cm): sideways twitch
  head  heading (deg)
  gz    drawn height (cm): bobbing
and reports p50 / p99 and the share of car-frames above a visible threshold (pos 1.5 cm, head 0.3 deg, gz 1 cm at 60 fps).
  python3 tools/jitter_probe.py <world> [--workers 2] [--secs 40] [--fps 60] [--at X,Y]"""
import argparse, math, os, random, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))
ap = argparse.ArgumentParser()
ap.add_argument("world"); ap.add_argument("--workers", type=int, default=2); ap.add_argument("--secs", type=float, default=40)
ap.add_argument("--fps", type=float, default=60); ap.add_argument("--at", default="0,0"); ap.add_argument("--dmax", type=float, default=90)
ap.add_argument("--cars", type=int, default=110); ap.add_argument("--buses", default="", help="osm dir: measure the city buses instead of the cars"); ap.add_argument("--jitter_dt", type=float, default=0.0, help="random +- frame time noise (s)")
a = ap.parse_args()
if a.workers:
    os.environ["SK242_WORKERS"] = str(a.workers)
else:
    os.environ["SK242_TRAFFIC_PROC"] = "0"
import numpy as np, actors, signals, trafficproc, world as W
w = W.World(a.world)
sim = actors.Sim(w, random.Random(3), a.cars, 80)
L = signals.Signals(w); sim.traffic.signals = sim.lights = L
sim.clock.hour = 17.5
if a.buses:
    import transit
    sim.transit = transit.Transit(sim, a.buses)
cx, cy = (float(v) for v in a.at.split(","))
sim.teleport(cx, cy)
if sim.mode == "car":
    sim.exit_car()
if sim.car in sim.bodies:
    sim.bodies.remove(sim.car)
sim.tproc = trafficproc.start(sim, w) if a.workers else None
if a.workers and (sim.tproc is None or not sim.tproc.wait_ready()):
    sys.exit("no worker")
wk = sim.walker; hx, hy = wk.x, wk.y
inp = {"throttle": 0.0, "steer": 0.0, "handbrake": False, "horn": False, "move": (0, 0), "run": False}
hist = {}
P, LAT, H, G = [], [], [], []
frames = int(a.secs * a.fps); rng = random.Random(1)
t_next = time.perf_counter(); t_last = t_next
for f in range(frames):
    wk.x, wk.y = hx, hy
    now = time.perf_counter()
    dt = 1.0 / a.fps if f == 0 else min(0.1, now - t_last)
    t_last = now
    L.update(dt)
    sim.update(dt, inp, 1)
    if f < a.fps * 10:
        pass
    seen = set()
    objs = [(id(bus.body), bus.body.x, bus.body.y, bus.body.h, bus.body.az or 0.0, math.hypot(bus.body.vx, bus.body.vy))
            for bus in sim.transit.buses] if a.buses else \
        [(c.uid if getattr(c, "uid", None) is not None else id(c), c.x, c.y, c.h, c.gz or 0.0, c.v) for c in sim.traffic.cars]
    for k, ox, oy, oh, oz, ov in objs:
        if (ox - hx) ** 2 + (oy - hy) ** 2 > a.dmax ** 2:
            continue
        seen.add(k)
        q = hist.setdefault(k, [])
        q.append((ox, oy, oh, oz, dt, ov))
        if len(q) > 3:
            q.pop(0)
        if len(q) == 3 and f > a.fps * 10 and q[1][5] > 2.0 and q[2][5] > 2.0:
            (x0, y0, h0, g0, _, _), (x1, y1, h1, g1, d1, _), (x2, y2, h2, g2, d2, _) = q
            r = d2 / d1                                              # scale the earlier step to this frame's length
            vx0, vy0 = (x1 - x0) * r, (y1 - y0) * r
            dh0 = math.remainder(h1 - h0, math.tau) * r
            cs, sn = math.cos(dh0), math.sin(dh0)
            px, py = vx0 * cs - vy0 * sn, vx0 * sn + vy0 * cs            # previous step turned by the previous turn
            ex, ey = (x2 - x1) - px, (y2 - y1) - py
            P.append(math.hypot(ex, ey) * 100)
            LAT.append(abs(-ex * math.sin(h2) + ey * math.cos(h2)) * 100)
            H.append(abs(math.degrees(math.remainder(h2 - h1, math.tau) - dh0)))
            G.append(abs((g2 - g1) - (g1 - g0) * r) * 100)
    for k in list(hist):
        if k not in seen:
            del hist[k]
    t_next += 1.0 / a.fps + (rng.uniform(-a.jitter_dt, a.jitter_dt) if a.jitter_dt else 0.0)
    s = t_next - time.perf_counter()
    if s > 0:
        time.sleep(s)
    else:
        t_next = time.perf_counter()
if sim.tproc is not None:
    print("fleet", getattr(getattr(sim.tproc, "fleet", None), "stats", None))
    sim.tproc.stop()
def row(name, v, thr):
    v = np.array(v)
    return f"{name:5s} p50 {np.percentile(v,50):6.2f} p99 {np.percentile(v,99):7.2f} over{thr:g}: {np.mean(v > thr)*100:5.2f}%"
print(f"car-frames {len(P)}")
print(row("pos", P, 1.5)); print(row("lat", LAT, 1.0)); print(row("head", H, 0.3)); print(row("gz", G, 1.0))
os._exit(0)
