"""Junction manners for vehicles that follow a route of their own (buses, ambulances and fire engines, police not on a
chase, any waypoint-driven body), so they behave like the AI traffic in actors.Traffic:

  don't block the box   a vehicle only enters a junction when the road beyond it has room for its whole length; else it
                        waits before the box (A/B Street's block-the-box rule, the old exit check of Traffic._reserve_exits)
  give way              at a junction without lights it waits while traffic is crossing the box or holds the right of way
                        there (a Traffic exit claim), the way the AI cars do at the yield line
  patience              after YIELD_PATIENCE s of giving way it goes when the box is physically clear (last-resort release)

gate() returns the distance in metres it may still drive before stopping (None: no reason to stop), for brake_speed().
Vehicles on an emergency call skip the give-way rule (they push through), but still never enter a box they cannot
leave, because nobody else can move out of their way inside it. Police on a chase skip the gate entirely."""
import math

BOX_SCALE = 0.9           # a junction's box: this share of its Traffic.junctions radius
LOOK = 55.0               # m of route searched for the next junction
YIELD_PATIENCE = 12.0     # s
CLEAR_EXTRA = 2.5         # m of room wanted beyond the vehicle's own length after the box


def _index(sim):
    """Junction centres (x, y, radius, lit) in a 32 m grid, built once per world."""
    idx = getattr(sim, "_jgate_idx", None)
    if idx is not None:
        return idx
    tr = sim.traffic
    lit = []
    lights = getattr(sim, "lights", None)
    if lights is not None and getattr(lights, "nodes", None):
        lit = [p for p, _ in lights.nodes.values()]
    idx = {}
    seen = set()
    for e in sim.w.edges:
        if not e["drive"]:
            continue
        for n, p in ((e["a"], e["pts"][0]), (e["b"], e["pts"][-1])):
            if n in seen or n not in tr.junctions:
                continue
            seen.add(n)
            r = max(4.0, tr.junctions[n] * BOX_SCALE)
            signal = any((p[0] - lx) ** 2 + (p[1] - ly) ** 2 < 400.0 for lx, ly in lit)
            idx.setdefault((int(p[0] // 32), int(p[1] // 32)), []).append((p[0], p[1], r, signal, n))
    sim._jgate_idx = idx
    return idx


def _near_junctions(idx, x, y):
    i, j = int(x // 32), int(y // 32)
    for di in (-1, 0, 1):
        for dj in (-1, 0, 1):
            yield from idx.get((i + di, j + dj), ())


def _walk(points, step=2.0):
    """(distance, x, y, heading) every `step` m along a polyline."""
    d = 0.0
    for (ax, ay), (bx, by) in zip(points, points[1:]):
        sl = math.hypot(bx - ax, by - ay)
        if sl < 1e-6:
            continue
        h = math.atan2(by - ay, bx - ax)
        t = 0.0
        while t < sl:
            yield d + t, ax + (bx - ax) * t / sl, ay + (by - ay) * t / sl, h
            t += step
        d += sl
    if len(points) >= 2:
        (ax, ay), (bx, by) = points[-2], points[-1]
        yield d, bx, by, math.atan2(by - ay, bx - ax)


def _vehicles(sim, x, y, r):
    out = []
    r2 = r * r
    for c in getattr(sim.traffic, "cars", ()):
        if (c.x - x) ** 2 + (c.y - y) ** 2 < r2:
            out.append((c, c.x, c.y, c.h, -2.2 if c.rev > 0 else c.v, c.gz))
    for b in sim.bodies:
        if not b.exploded and (b.x - x) ** 2 + (b.y - y) ** 2 < r2:
            out.append((b, b.x, b.y, b.h, b.vx * math.cos(b.h) + b.vy * math.sin(b.h), b.az))
    return out


def gate(sim, b, points, emergency=False, dt=0.0, careful=False):
    """Metres body b may still drive along `points` (its route ahead, first point near the body) before it has to wait.
    emergency: skip giving way. careful: give way at lit junctions too (a police car going through a red), and also to
    crossing traffic that is about to enter the box."""
    import vehicles
    if len(points) < 2 or getattr(sim, "traffic", None) is None:
        b.gate_t = 0.0
        return None
    idx = _index(sim)
    hl, hw = vehicles.HALF_L[b.kind], vehicles.HALF_W[b.kind]
    for jx, jy, r, _signal, _n in _near_junctions(idx, b.x, b.y):
        if (b.x - jx) ** 2 + (b.y - jy) ** 2 < (r + hl * 0.5) ** 2:
            b.gate_t = 0.0
            return None                                       # already in the box: clear it
    box = None
    route = list(_walk(points))
    for d, x, y, h in route:
        if d > LOOK:
            break
        for jx, jy, r, signal, n in _near_junctions(idx, x, y):
            if (x - jx) ** 2 + (y - jy) ** 2 < r * r:
                box = (d, jx, jy, r, signal, n)
                break
        if box:
            break
    if box is None:
        b.gate_t = 0.0
        return None
    d_in, jx, jy, r, signal, node = box
    d_out = next((d for d, x, y, h in route if d > d_in and (x - jx) ** 2 + (y - jy) ** 2 > r * r), None)
    if d_out is None:
        b.gate_t = 0.0
        return None                                           # the route ends inside (a stop in the box): nothing to keep clear
    stop = max(0.0, d_in - hl - 0.5)
    az = getattr(b, "az", None)
    near = _vehicles(sim, jx, jy, r + 2 * hl + 25.0)
    # 1. don't block the box: the road after it must have room for the whole vehicle
    need = d_out + 2 * hl + CLEAR_EXTRA
    for d, x, y, h in route:
        if d < d_out:
            continue
        if d > need:
            break
        for o, ox, oy, oh, ov, oz in near:
            if o is b or ov > 1.0:
                continue
            if az is not None and oz is not None and abs(az - oz) > 2.5:
                continue
            ohw, ohl = vehicles.HALF_W[o.kind], vehicles.HALF_L[o.kind]
            dx, dy = ox - x, oy - y
            along = dx * math.cos(h) + dy * math.sin(h)
            across = -dx * math.sin(h) + dy * math.cos(h)
            if abs(across) < hw + ohw * 0.6 + 0.2 and -ohl - 1.0 < along < ohl + 2.0:
                b.gate_t = getattr(b, "gate_t", 0.0) + dt
                return stop
    if (signal and not careful) or emergency:
        b.gate_t = 0.0
        return None                                           # the lights decide who goes (signals.red_ahead does the rest)
    # 2. give way without lights: traffic crossing the box, or a car that holds the way there
    wait = getattr(b, "gate_t", 0.0)
    bh = route[0][3]
    for o, ox, oy, oh, ov, oz in near:
        if o is b or (az is not None and oz is not None and abs(az - oz) > 2.5):
            continue
        crossing = abs(math.remainder(oh - bh, math.tau)) > 0.5
        if not crossing:
            continue
        in_box = (ox - jx) ** 2 + (oy - jy) ** 2 < r * r
        claim = getattr(o, "claim", None)
        holds = claim is not None and claim[1] == node and (ox - jx) ** 2 + (oy - jy) ** 2 < (r + 25.0) ** 2
        coming = careful and ov > 2.0 and (ox - jx) ** 2 + (oy - jy) ** 2 < (r + 20.0) ** 2 \
            and (jx - ox) * math.cos(oh) + (jy - oy) * math.sin(oh) > 0.0
        if (in_box and abs(ov) > 0.8) or ((holds or coming) and (wait < YIELD_PATIENCE or careful)):
            b.gate_t = wait + dt
            return stop
    b.gate_t = 0.0
    return None
