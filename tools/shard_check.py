"""Headless check of the sharded traffic workers (trafficproc.py): drives only the AI traffic, no window.
  python tools/shard_check.py --world data/cache/w3200 --workers 1 3 0 --frames 1500
0 workers = the AI in this process.  Prints cars, mean speed, standing share, pairs of cars closer than 1.6 m, handoffs and
worker times, so the sharded runs can be compared with the single one (same map and seed, not bit-identical)."""
import argparse
import math
import os
import random
import sys
import time
from types import SimpleNamespace

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))


def run(path, n, frames, target, npeds, drive=0.0):
    os.environ["SK242_WORKERS"] = str(max(1, n))
    import actors
    import trafficproc
    import traffic_tuning
    import world as world_mod
    import stations
    w = world_mod.World(path, lean=True)
    traffic_tuning.startup(w, lambda _s: None)
    rng = random.Random(7)
    sim = SimpleNamespace(w=w, rng=rng, clock=trafficproc._Clock(), aggro=1, trains=trafficproc._Trains({}), peds=SimpleNamespace(list=[]),
                          lights=None, view_rect=None, client=False)
    tr = actors.Traffic(w, rng, target)
    tr.sim = sim
    tr.signals = traffic_tuning.signals_for(w)
    sim.traffic = tr
    sim.lights = tr.signals
    sim.stations = stations.Stations(sim)
    ped = None
    if npeds:
        ped = actors.Peds(w, rng, npeds)
        ped.sim = sim
        sim.bodies = []
        sim.peds = ped
    tp = None
    if n:
        tp = trafficproc.TrafficProc(sim, w, report=lambda s: None, n=n)
        assert tp.wait_ready(), "workers did not start"
    fx, fy, dt = 0.0, 0.0, 1 / 30
    for _ in range(target):                                   # the game starts with a crowd of cars the workers have never heard of
        tr.spawn(fx, fy, 0, 400)
    ages = []
    cars_n, vs, stand, close, hand, wms, pms, pstat = [], [], [], 0, 0, [], [], []
    for f in range(frames):
        fx += drive * dt                                      # the player drives east
        if drive:
            tr.travel = (1.0 if drive > 0 else -1.0, 0.0)
            if f % 6 == 0:                                    # Sim._despawn_behind
                tr.cars[:] = [c for c in tr.cars if not actors.behind(tr.travel, fx, fy, c.x, c.y)]
        if tp is not None and f % 300 == 299:
            print(f"   f{f}: cars per worker {[sum(1 for c in tr.cars if tp.owner.get(c.uid) == i) for i in range(n)]}, borders {[round(float(e)) for e in tp.sh.edges]}, focus {fx:.0f}")
        if tp is not None:
            while tp.pending and not all(x.stash is not None or x.tx_err is not None for x in tp.ws):
                time.sleep(0.0005)
            before = dict(tp.owner)
            sent = tp.sent_at
            if not tp.step(dt, fx, fy, [], ped.list if ped else [], None):
                raise SystemExit("workers failed")
            hand += sum(1 for u, o in tp.owner.items() if before.get(u, o) != o)
            if tp.sent_at != sent and sent:
                ages.append((time.perf_counter() - sent) * 1000)
                wms.append(tp.ms)
        else:
            t0 = time.perf_counter()
            tr.update(dt, fx, fy, [], ped.list if ped else [], None)
            wms.append((time.perf_counter() - t0) * 1000)
        if ped:
            t0 = time.perf_counter()
            ped.update(dt, fx, fy, [], lambda *a, **k: None)
            if tp is not None:
                tp.peds_post(fx, fy)
            pms.append((time.perf_counter() - t0) * 1000)
            if f >= frames // 3:
                pstat.append((len(ped.list), sum(1 for q in ped.list if q.remote), sum(math.hypot(q.vx, q.vy) for q in ped.list if q.mode == 'walk') / max(1, sum(1 for q in ped.list if q.mode == 'walk'))))
        if f % 40 == 20 and tr.cars:                          # the game takes cars out of the traffic (crashes, jacking)
            tr.cars.remove(tr.cars[(f * 7) % len(tr.cars)])
        if f >= frames // 3:
            cs = tr.cars
            cars_n.append(len(cs))
            if cs:
                vs.append(sum(c.v for c in cs) / len(cs))
                stand.append(sum(1 for c in cs if c.v < 0.3) / len(cs))
            if f % 10 == 0:
                for i, a in enumerate(cs):
                    for b in cs[i + 1:]:
                        if abs(a.x - b.x) < 1.6 and abs(a.y - b.y) < 1.6 and abs(a.gz - b.gz) < 2:
                            close += 1
    if tp is not None:
        uids = [c.uid for c in tr.cars]
        assert len(uids) == len(set(uids)), "duplicate car numbers"
        assert all(hasattr(c, "e") and hasattr(c, "v") for c in tr.cars), "half-built car"
        tp.stop()
    m = lambda l: sum(l) / max(1, len(l))
    if ped:
        pids = [q.pid for q in ped.list]
        assert len(pids) == len(set(pids)), "duplicate pedestrians"
        print(f"   peds {m([a for a, _b, _c in pstat]):.0f} (in workers {m([b for _a, b, _c in pstat]):.0f}), walking speed {m([c for _a, _b, c in pstat]):.2f}, "
              f"main-thread Peds.update+post {m(pms):.2f} ms")
    for label, samples in (("simulation", wms), ("dispatch interval", ages)):
        if samples:
            samples.sort()
            print(f"   {label} ms p95 {samples[int(.95 * len(samples))]:.2f} p99 {samples[int(.99 * len(samples))]:.2f}")
    print(f"workers={n}: cars {m(cars_n):.0f}  mean v {m(vs):.2f}  standing {100 * m(stand):.1f}%  close pairs {close}  "
          f"owner changes {hand}  worker ms {m(wms):.2f}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--world", required=True)
    ap.add_argument("--workers", type=int, nargs="+", default=[1, 3, 0])
    ap.add_argument("--frames", type=int, default=1500)
    ap.add_argument("--target", type=int, default=90)
    ap.add_argument("--peds", type=int, default=0)
    ap.add_argument("--drive", type=float, default=0.0, help="focus speed east, m/s")
    a = ap.parse_args()
    for n in a.workers:
        run(a.world, n, a.frames, a.target, a.peds, a.drive)
