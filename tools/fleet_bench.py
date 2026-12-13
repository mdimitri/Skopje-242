"""Special-vehicle benchmark: buses (normal, double-decker, articulated), ambulances, fire engines and police units driven by
their own controllers (transit.py, services.py, wanted.py), in the game's own Sim next to the AI traffic, at one junction.

Calls are made the way the game makes them: a pedestrian lies dead (ambulance), a parked car burns (fire engine), the
player gets wanted stars (police).  For every AI-driven body within VIEW m of the player it measures:
  stand     share of its time standing (< 0.3 m/s) when it is not at a stop / working / held by a red light or rail gate
  stuck20   bodies that stood > 20 s in one go (same exclusions)
  box       seconds standing inside a junction box (same exclusions): it blocks the cross traffic
  overlap   samples (4/s) of its box interpenetrating a traffic car or another body by > 0.1 m
  blocking  traffic cars stuck > 5 s right behind / beside it (mean count)
  speed     mean speed while moving
and for the AI traffic cars round the junction ("cars"): box_s (car-seconds standing in a junction box), stuck60 (cars that
stood > 60 s in one go), thru (cars that came within 20 m of the junction: its throughput).
Usage: python3 tools/fleet_bench.py --root <checkout> --world <dir> --osm <dir> --at=X,Y [--secs 240] [--seed 1] [--police 2] [--out f]"""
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
ap.add_argument("--secs", type=float, default=240)
ap.add_argument("--warm", type=float, default=20)
ap.add_argument("--seed", type=int, default=1)
ap.add_argument("--police", type=int, default=2, help="wanted stars to keep (0 = no police)")
ap.add_argument("--hour", type=float, default=17.5)
ap.add_argument("--out", default=None)
ap.add_argument("--fast", action="store_true", help="repeatable and leaner: counted route-search budget, a camera rectangle over the junction (far actors step at a third of the rate, as in the game)")
ap.add_argument("--peds", type=int, default=110)
ap.add_argument("--small", action="store_true", help="simulate a smaller area round the junction (cars appear 170-260 m out, dropped beyond 320 m, "
                "the car count scaled to the same density): about half the work, same traffic near the junction")
ap.add_argument("--boxwhy", action="store_true", help="print traffic cars standing > 5 s in a junction box (every 5 s)")
ap.add_argument("--why", action="store_true", help="print what is round a vehicle standing 15 s in a junction box")
ap.add_argument("--tune", action="append", default=[], help="override a game constant for this run, e.g. actors.Traffic.EXIT_ETA=0.8")
a = ap.parse_args()
os.environ["SK242_TRAFFIC_PROC"] = "0"
os.environ["SK242_PED_PROC"] = "0"
sys.path.insert(0, os.path.join(os.path.abspath(a.root), "src"))
random.seed(a.seed)
import actors          # noqa: E402
import driving         # noqa: E402
import signals         # noqa: E402
import transit         # noqa: E402
import vehicles        # noqa: E402
import world as W      # noqa: E402
import ast, importlib  # noqa: E402,E401
for t_ in a.tune:                                                # parameter sweeps: module.Class.NAME=value
    path_, val_ = t_.split("=", 1)
    *own_, name_ = path_.split(".")
    obj_ = importlib.import_module(own_[0])
    for o_ in own_[1:]:
        obj_ = getattr(obj_, o_)
    assert hasattr(obj_, name_), path_
    setattr(obj_, name_, ast.literal_eval(val_))

VIEW, DT = 140.0, 1.0 / 30.0
BENCH_VERSION = 3                                                # tools/fleet_suite.py cache key: bump when scenario or metrics change

WHY = {}                                                         # body id -> last limiting inputs of its controller (--why)
if a.why:
    import junctiongate, services, wanted                        # noqa: E402

    def _rec(key, f, body_of):
        def g(*args, **kw):
            r = f(*args, **kw)
            try:
                WHY.setdefault(k_ if isinstance(k_ := body_of(args), tuple) else id(k_), {})[key] = (None if r is None else
                    tuple(round(x, 1) if isinstance(x, float) else x for x in r) if isinstance(r, tuple) else round(r, 1) if isinstance(r, float) else r)
            except Exception:
                pass
            return r
        return g
    junctiongate.gate = _rec("gate", junctiongate.gate, lambda a_: a_[1])
    for mod in (transit, services, wanted):                      # road_control_speed(sim, x, y, ...): keyed by the position it was asked at
        mod.road_control_speed = _rec("red", mod.road_control_speed, lambda a_: (round(a_[1], 1), round(a_[2], 1)))
    transit.Transit._gap = _rec("gap", transit.Transit._gap, lambda a_: a_[1].body)
    transit.Transit._swept_traffic_gap = _rec("swept", transit.Transit._swept_traffic_gap, lambda a_: a_[1])
    transit.Transit._pedestrian_in_path = _rec("ped", transit.Transit._pedestrian_in_path, lambda a_: a_[1].body)
    services.Services._gap = _rec("gap", services.Services._gap, lambda a_: a_[1])
    wanted.Wanted._gap = _rec("gap", wanted.Wanted._gap, lambda a_: a_[1])
cx, cy = (float(v) for v in a.at.split(","))
wd = W.World(a.world)
if a.fast:
    import crosswalks
    crosswalks.COUNTED = 120                                     # ~2 ms of route search on the PC, counted: same result on any machine
NCARS = 110
if a.small:
    actors.Traffic.SPAWN_R, actors.Traffic.KEEP_R = (170.0, 260.0), 320.0
    NCARS = 75                                                   # (measured: as many cars near the junction as the full area gives)
sim = actors.Sim(wd, random.Random(a.seed), NCARS, a.peds)
if a.fast:
    sim.view_rect = (cx - VIEW - 20, cy - VIEW - 20, cx + VIEW + 20, cy + VIEW + 20)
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
inp = {"throttle": 0, "steer": 0, "handbrake": False, "horn": False, "move": (0.0, 0.0), "run": False, "attack": False,
       "buy": None, "jump": False}
T = sim.traffic
_t_update = T.update                                             # the observer is a camera, not a pedestrian in the way: it stands
T.update = lambda dt, fx, fy, bodies, peds, walker=None: _t_update(dt, fx, fy, bodies, peds, None)   # on the corner kerb that turning trucks cut
jpos = {}
for e in wd.edges:
    if e["drive"]:
        for n, p in ((e["a"], e["pts"][0]), (e["b"], e["pts"][-1])):
            if n in T.junctions:
                jpos[n] = (p[0], p[1], max(jpos.get(n, (0, 0, 0.0))[2], e["w"] / 2))   # half the widest arm, not T.junctions: the
                                                                        # measured box must not move when an AI change resizes boxes
jcell = collections.defaultdict(list)
for n, (x, y, r) in jpos.items():
    jcell[(int(x // 32), int(y // 32))].append((x, y, r))


def in_box(x, y):
    i, j = int(x // 32), int(y // 32)
    for di in (-1, 0, 1):
        for dj in (-1, 0, 1):
            for jx, jy, r in jcell.get((i + di, j + dj), ()):
                if (x - jx) ** 2 + (y - jy) ** 2 < (r * 0.8) ** 2:
                    return True
    return False


def box(x, y, h, hw, hl):
    c, s = math.cos(h), math.sin(h)
    return [(x + c * p - s * q, y + s * p + c * q) for p, q in ((hl, hw), (hl, -hw), (-hl, -hw), (-hl, hw))]


def secs(o):
    """The game's own collision boxes, one per rigid section (bendy bus halves, tractor + trailer)."""
    return [box(x, y, h, hw, hl) for x, y, h, hl, hw in actors.parts(o)] if hasattr(o, "trh") else \
        [box(o.x, o.y, o.h, vehicles.HALF_W[o.kind], vehicles.HALF_L[o.kind])]


def pens(As, Bs):
    return max(pen(A, B) for A in As for B in Bs)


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


def why_box(c):
    """What a car standing in a junction box stands for: its own reason, or behind a car (cross = across its path,
    oncoming, same = same direction) and that car's reason, down the chain."""
    tag, seen = "", {c}
    for _ in range(8):
        bk = c.blk
        if isinstance(bk, actors.Car) and bk not in seen:
            dh = math.cos(bk.h - c.h)
            tag += "same>" if dh > 0.7 else "onc>" if dh < -0.7 else "cross>"
            seen.add(bk)
            c = bk
            continue
        return tag + ("exit" if c in T._blocked_exits else "loop" if isinstance(bk, actors.Car) else "body" if isinstance(bk, actors.Body)
                      else "ped" if bk is not None else "queued" if c in T.waitfor else "ghost" if c.ghost > 0 else
                      "moving" if c.v >= 0.3 else "turn" if abs(c.turn) > 0.5 else "other")
    return tag + "long"


def classify():
    out = {}
    for bus in getattr(sim.transit, "buses", ()):
        b = bus.body
        k = "artic" if b.kind == vehicles.ARTIC_BUS else "dd" if vehicles.DIMS[b.kind][2] > 4.0 else "bus"
        out[id(b)] = (k, b, bus.wait > 0)
    for j in sim.services.jobs:
        if j.body is not None:
            out[id(j.body)] = ("amb" if j.kind == "amb" else "fire", j.body, j.state != "drive")
    wn = getattr(sim, "wanted", None)
    for u in getattr(wn, "units", ()) or ():
        b = getattr(u, "body", None)
        if b is not None and id(b) not in out:              # parked by the player or crew out: not driving
            out[id(b)] = ("police", b, u.state != "drive" or (b.x - hx) ** 2 + (b.y - hy) ** 2 < 45.0 ** 2)
    return out


st = collections.defaultdict(lambda: collections.Counter())
standing = {}
stuck20 = collections.defaultdict(set)
stuck_at = []
rng = random.Random(a.seed)
n = int((a.warm + a.secs) / DT)
near_n = near_k = 0
car_box, car_stuck60, car_thru = 0.0, set(), set()
box_why = collections.Counter()
t0 = time.perf_counter()
for k in range(n):
    t = k * DT
    wk.x, wk.y, wk.vx, wk.vy = hx, hy, 0.0, 0.0
    wk.health = max(wk.health, 50)
    if k % int(25 / DT) == int(5 / DT):                       # an ambulance call: someone lies dead 60-150 m away
        cand = [p for p in sim.peds.list if p.mode == "walk" and 60 ** 2 < (p.x - hx) ** 2 + (p.y - hy) ** 2 < 150 ** 2]
        if cand:
            p = rng.choice(cand)
            p.mode, p.t, p.hp = "dead", 80.0, 0
    if k % int(40 / DT) == int(12 / DT):                      # a fire call: a parked car burns
        cand = [b for b in sim.bodies if b.speed < 0.2 and not b.service and b.ctl is None and not b.exploded
                and 50 ** 2 < (b.x - hx) ** 2 + (b.y - hy) ** 2 < 150 ** 2]
        if cand:
            b = rng.choice(cand)
            b.health, b.burn = 0.0, 1.0
    wn = getattr(sim, "wanted", None)
    if a.police and wn is not None and t > 8 and getattr(wn, "level", 0) < a.police:
        wn.set_level(a.police)
    lights.update(DT)
    sim.update(DT, inp, 1)
    if t < a.warm:
        continue
    bodies = classify()
    cars = [c for c in T.cars if (c.x - hx) ** 2 + (c.y - hy) ** 2 < (VIEW + 20) ** 2]
    near_n += len(cars)
    near_k += 1
    if k % 8 == 0:                                               # the traffic cars round the junction (many more than special vehicles)
        for c in cars:
            if c.v < 0.3 and in_box(c.x, c.y):
                car_box += 8 * DT
                wb_ = why_box(c)
                box_why[wb_] += 8 * DT
                if a.boxwhy and k % 150 == 0 and c.stuck > 5.0:
                    e_ = wd.edges[c.e]
                    print("BOX", wb_, round(c.x), round(c.y), vehicles.IDS[c.kind], "stuck", round(c.stuck, 1), "turn", round(c.turn, 2),
                          "rem", round(e_["len"] - c.s, 1), "claim", c in T.exit_claims, "creep", c.creep == c.e, "red", T._red_rem(c, e_["len"], T.signals),
                          "internal", c.e in T.internal_links, "ghost", round(c.ghost, 1), "soft", c in T.soft, "rev", round(c.rev, 1), "cool", round(c.cool, 1),
                          "blk", type(c.blk).__name__, "bstuck", round(getattr(c.blk, "stuck", -1), 1), "bturn", round(getattr(c.blk, "turn", 0), 2), flush=True)
                    for o_ in (c, c.blk) if isinstance(c.blk, actors.Car) else (c,):
                        print("   ", vehicles.IDS[o_.kind], {f_: (round(v_, 2) if isinstance(v_, float) else v_) for f_ in ("e", "d", "s", "lane", "lidx", "avoid", "shift", "yld", "man", "turn", "nxt", "h", "x", "y")
                                                      if (v_ := getattr(o_, f_, None)) is not None}, "edge w", wd.edges[o_.e]["w"], "lanes", len(T.lanes_of(wd.edges[o_.e], o_.d)), flush=True)
            if c.stuck > 60.0:
                car_stuck60.add(id(c))
            if (c.x - cx) ** 2 + (c.y - cy) ** 2 < 20.0 ** 2:
                car_thru.add(id(c))
    for key, (cls, b, excused) in bodies.items():
        if (b.x - hx) ** 2 + (b.y - hy) ** 2 > VIEW ** 2 or b.exploded:
            continue
        s = st[cls]
        s["t"] += DT
        sp = math.hypot(b.vx, b.vy)
        held = driving.road_control_speed(sim, b.x, b.y, b.h, vehicles.HALF_L[b.kind], sp) < 1.0
        if sp < 0.3 and not excused and not held:
            s["stand"] += DT
            standing[key] = standing.get(key, 0.0) + DT
            if standing[key] > 20.0:
                if key not in stuck20[cls]:                      # where and why: the nearest vehicle ahead
                    fx_, fy_ = math.cos(b.h), math.sin(b.h)
                    ahead = min(((((o.x - b.x) * fx_ + (o.y - b.y) * fy_), abs(-(o.x - b.x) * fy_ + (o.y - b.y) * fx_), vehicles.IDS[o.kind], o)
                                 for o in (*T.cars, *sim.bodies) if o is not b and 0 < (o.x - b.x) * fx_ + (o.y - b.y) * fy_ < 25
                                 and abs(-(o.x - b.x) * fy_ + (o.y - b.y) * fx_) < 4), default=None, key=lambda r: r[0])
                    info = None
                    if ahead is not None:
                        o = ahead[3]                             # what the vehicle ahead waits on: b itself means a mutual standoff
                        ob = getattr(o, "blk", None)
                        info = (round(ahead[0], 1), round(ahead[1], 1), ahead[2], "car" if isinstance(o, actors.Car) else "body",
                                round(getattr(o, "stuck", -1), 1), "B" if ob is b else (vehicles.IDS[ob.kind] if getattr(ob, "kind", None) is not None else type(ob).__name__ if ob is not None else None),
                                round(math.remainder(getattr(o, "h", 0) - b.h, math.tau), 1))
                    stuck_at.append((cls, round(b.x), round(b.y), in_box(b.x, b.y), info))
                    if a.why:
                        print("STUCK", cls, round(b.x, 1), round(b.y, 1), "info", info, "why", WHY.get(id(b)),
                              "red", WHY.get((round(b.x, 1), round(b.y, 1)), {}).get("red"), flush=True)
                        if ahead is not None and isinstance(ahead[3], actors.Car):
                            o = ahead[3]                         # the car in front: why does it not move or ghost?
                            print("  CAR", {k: (round(v, 2) if isinstance(v, float) else v) for k in ("e", "d", "s", "v", "stuck", "ghost", "rev", "turn", "nxt", "turnaround",
                                                                                         "stn", "man", "shift", "avoid", "yld", "cool", "lidx", "claim")
                                            if (v := getattr(o, k, "-")) != "-"},
                                  "blk", type(o.blk).__name__, "queued", T._queued(o), "soft", o in T.soft,
                                  "waitfor", type(T.waitfor.get(o)).__name__, "GHOST_TURN", T.GHOST_TURN, flush=True)
                            import junctiongate as jg_
                            print("  STANDOFF b->o", jg_._in_path(b.x, b.y, b.h, vehicles.HALF_L[b.kind], vehicles.HALF_W[b.kind], o.x, o.y, o.h, vehicles.HALF_L[o.kind], vehicles.HALF_W[o.kind]),
                                  "o->b", jg_._in_path(o.x, o.y, o.h, vehicles.HALF_L[o.kind], vehicles.HALF_W[o.kind], b.x, b.y, b.h, vehicles.HALF_L[b.kind], vehicles.HALF_W[b.kind]),
                                  "so_t", round(getattr(b, "so_t", -1), 2), "rank", getattr(b, "so_rank", None), "backoff", getattr(b, "backoff", None),
                                  "car sees", type(T._body_standoff(o)).__name__, "cool", round(o.cool, 2), "speed b", round(b.speed, 2), flush=True)
                            seen_ = {o}
                            while True:                          # and down the chain it waits on (what it is blocked by, else queued behind)
                                nx_ = o.blk if isinstance(getattr(o, "blk", None), actors.Car) else T.waitfor.get(o)
                                if nx_ is None or nx_ in seen_:
                                    break
                                o = nx_
                                seen_.add(o)
                                print("   ->", vehicles.IDS[o.kind], round(o.x, 1), round(o.y, 1), "h", round(o.h, 2), "v", round(o.v, 2), "stuck", round(o.stuck, 1),
                                      "ghost", round(o.ghost, 2), "soft", o in T.soft, "queued", T._queued(o), "turn", round(o.turn, 2), "blk", type(o.blk).__name__, "nxt", o.nxt, "rev", round(o.rev, 1), "turnaround", o.turnaround is not None,
                                      "e", o.e, "s", round(o.s, 1), "claim", getattr(o, "claim", None), flush=True)
                stuck20[cls].add(key)
            if in_box(b.x, b.y):
                s["box"] += DT
                if a.why and 15.0 <= standing[key] < 15.0 + DT * 1.5:     # why is it standing in a junction?
                    near = sorted(((round(math.hypot(o.x - b.x, o.y - b.y), 1), vehicles.IDS[o.kind], round(getattr(o, "v", None) if hasattr(o, "v") else math.hypot(o.vx, o.vy), 1))
                                   for o in (*T.cars, *sim.bodies) if o is not b and (o.x - b.x) ** 2 + (o.y - b.y) ** 2 < 15 ** 2))[:6]
                    print("WHY", cls, round(b.x, 1), round(b.y, 1), "h", round(b.h, 2), "ctl", b.ctl, "gate_t", round(getattr(b, "gate_t", 0), 1),
                          "near", near, flush=True)
        else:
            standing[key] = 0.0
        if sp >= 0.3:
            s["moving_t"] += DT
            s["dist"] += sp * DT
        if k % 8 == 0:
            A = secs(b)
            hl = vehicles.HALF_L[b.kind]
            for c in cars:
                if (c.x - b.x) ** 2 + (c.y - b.y) ** 2 < (hl + 4.0) ** 2:
                    if pens(A, secs(c)) > 0.1:
                        s["overlap"] += 1
                if c.stuck > 5.0 and c.blk is b:
                    s["blocking"] += 1
            for o in sim.bodies:
                if o is not b and not o.exploded and (o.x - b.x) ** 2 + (o.y - b.y) ** 2 < (hl + 6.0) ** 2:
                    if pens(A, secs(o)) > 0.1:
                        s["overlap_body"] += 1
            s["samples"] += 1
res = dict(root=os.path.basename(os.path.abspath(a.root)), at=a.at, seed=a.seed, secs=a.secs, wall=round(time.perf_counter() - t0, 1),
           cars_near=round(near_n / max(1, near_k), 1), cars_total=len(T.cars), stuck_at=stuck_at,
           cars=dict(box_s=round(car_box, 1), stuck60=len(car_stuck60), thru=len(car_thru), box_why={k: round(v, 1) for k, v in box_why.most_common()}))
for cls, s in st.items():
    tt = s["t"] or 1e-9
    res[cls] = dict(seen_s=round(s["t"], 1), stand=round(s["stand"] / tt, 3), box_s=round(s["box"], 1), stuck20=len(stuck20[cls]),
                    overlap=s["overlap"], overlap_body=s["overlap_body"], blocking=round(s["blocking"] / max(1, s["samples"]), 3),
                    speed=round(s["dist"] / max(1e-9, s["moving_t"]), 2))
print(json.dumps(res), flush=True)
if a.out:
    with open(a.out, "a") as f:
        f.write(json.dumps(res) + "\n")
os._exit(0)
