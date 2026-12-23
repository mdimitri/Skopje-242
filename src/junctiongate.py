"""Junction manners for vehicles that follow a route of their own (buses, ambulances and fire engines, police not on a
chase, any waypoint-driven body), so they behave like the AI traffic in actors.Traffic:

  don't block the box   a vehicle only enters a junction when the road beyond it has room for its whole length; else it
                        waits before the box (A/B Street's block-the-box rule, the old exit check of Traffic._reserve_exits)
  give way              at a junction without lights it waits while traffic is crossing the box or holds the right of way
                        there (a Traffic exit claim), the way the AI cars do at the yield line
  patience              after YIELD_PATIENCE s of giving way it goes when the box is physically clear (last-resort release)

gate() returns the distance in metres it may still drive before stopping (None: no reason to stop), for brake_speed().
standoff()             two vehicles nose to nose that both wait for the other: the one with the lower rank backs off
                        a few metres (an ambulance on a call outranks police off a chase, which outrank buses... a plain
                        car never backs off, so a route-driven body facing one does)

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
    lit = {}
    lights = getattr(sim, "lights", None)
    if lights is not None and getattr(lights, "nodes", None):
        for point, _ in lights.nodes.values():
            lit.setdefault((int(point[0]//32), int(point[1]//32)), []).append(point)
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
            signal = any((p[0] - lx) ** 2 + (p[1] - ly) ** 2 < 400.0 for lx, ly in _near_junctions(lit, *p))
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


_CELL = 24.0


def _actor_grids(sim):
    """Per-tick 24 m spatial grids of traffic cars, bodies, and active peds for O(1) neighbourhood lookups."""
    cars = getattr(getattr(sim, "traffic", None), "cars", ())
    bodies = getattr(sim, "bodies", ())
    peds = getattr(getattr(sim, "peds", None), "list", ())
    key = (getattr(sim, "t", None), len(cars), len(bodies), len(peds))
    cached = getattr(sim, "_actor_grid_cache", None)
    if cached is not None and cached[0] == key:
        return cached[1]
    inv = 1.0 / _CELL
    cg, bg, pg = {}, {}, {}
    for c in cars:
        cg.setdefault((int(c.x * inv), int(c.y * inv)), []).append(c)
    for b in bodies:
        bg.setdefault((int(b.x * inv), int(b.y * inv)), []).append(b)
    for p in peds:
        if p.mode in ("walk", "flee", "rage", "brawl"):
            pg.setdefault((int(p.x * inv), int(p.y * inv)), []).append(p)
    grids = (cg, bg, pg)
    sim._actor_grid_cache = (key, grids)
    return grids


def near_actors(sim, x, y, r):
    """(cars, bodies, peds) in cells overlapping [x-r..x+r, y-r..y+r]."""
    cg, bg, pg = _actor_grids(sim)
    inv = 1.0 / _CELL
    x0, x1 = math.floor((x - r) * inv), math.floor((x + r) * inv)
    y0, y1 = math.floor((y - r) * inv), math.floor((y + r) * inv)
    cs, bs, ps = [], [], []
    for ix in range(x0, x1 + 1):
        for iy in range(y0, y1 + 1):
            k = (ix, iy)
            if k in cg:
                cs.extend(cg[k])
            if k in bg:
                bs.extend(bg[k])
            if k in pg:
                ps.extend(pg[k])
    return cs, bs, ps


def _vehicles(sim, x, y, r):
    out = []
    r2 = r * r
    cs, bs, _ = near_actors(sim, x, y, r)
    for c in cs:
        if (c.x - x) ** 2 + (c.y - y) ** 2 < r2:
            out.append((c, c.x, c.y, c.h, -2.2 if c.rev > 0 else c.v, c.gz))
    for b in bs:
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
            if o is b or ov > 1.0 or math.cos(oh - h) < -0.3:      # oncoming: it stands in the other lane, not in our exit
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


STANDOFF_S = 3.0          # s nose to nose before the lower-ranked vehicle backs off
RANK_WAIT = 4.0           # s more for every rank it has over the other one


def _in_path(x, y, h, hl, hw, ox, oy, oh, ohl, ohw=0.0):
    """True when the other vehicle (its middle or any corner) lies in the strip in front of this one (from its middle to
    5 m beyond its nose, its width plus a hand): at any angle, not only nose to nose, also when they already touch."""
    hx, hy = math.cos(h), math.sin(h)
    ux, uy = math.cos(oh), math.sin(oh)
    for t, w in ((0.0, 0.0), (ohl, ohw), (ohl, -ohw), (-ohl, ohw), (-ohl, -ohw)):
        px, py = ox + ux * t - uy * w - x, oy + uy * t + ux * w - y
        along, across = px * hx + py * hy, -px * hy + py * hx
        if 0.0 < along < hl + 5.0 and abs(across) < hw + 0.3:
            return True
    return False


def standoff(sim, b, rank, dt):
    """True when body b (standing, on a route of its own) and a standing vehicle each stand in the other's path (nose to
    nose, or met at an angle in a box) long enough that b should back off a few metres; rank: how much right of way it
    has (0 = plain traffic car, which never backs off).  Equal ranks: the one with the lower id goes back first, so two
    buses don't both back away and meet again."""
    import vehicles
    b.so_rank = rank
    if abs(b.vx * math.cos(b.h) + b.vy * math.sin(b.h)) > 0.3:
        b.so_t = 0.0
        return False
    hl, hw = vehicles.HALF_L[b.kind], vehicles.HALF_W[b.kind]
    hx, hy = math.cos(b.h), math.sin(b.h)
    az = getattr(b, "az", None)
    face = None
    for o, ox, oy, oh, ov, oz in _vehicles(sim, b.x, b.y, hl + 16.0):
        if o is b or abs(ov) > 0.5 or math.cos(oh - b.h) > 0.7:     # moving, or the same way (a queue, not a standoff)
            continue
        if az is not None and oz is not None and abs(az - oz) > 2.5:
            continue
        ohl, ohw = vehicles.HALF_L[o.kind], vehicles.HALF_W[o.kind]
        if _in_path(b.x, b.y, b.h, hl, hw, ox, oy, oh, ohl, ohw) and _in_path(ox, oy, oh, ohl, ohw, b.x, b.y, b.h, hl, hw):
            d = (ox - b.x) ** 2 + (oy - b.y) ** 2
            if face is None or d < face[1]:
                face = (o, d)
    if face is None:
        b.so_t = 0.0
        return False
    o = face[0]
    orank = getattr(o, "so_rank", 0)
    wait = STANDOFF_S + RANK_WAIT * max(0, rank - orank)
    if rank == orank and id(b) > id(o):
        wait += RANK_WAIT                                     # the other one backs off first
    b.so_t = getattr(b, "so_t", 0.0) + dt
    if b.so_t < wait:
        return False
    for o2, ox, oy, oh, ov, oz in _vehicles(sim, b.x - hx * (hl + 3.0), b.y - hy * (hl + 3.0), 6.0):
        if o2 is b or (az is not None and oz is not None and abs(az - oz) > 2.5):
            continue
        dx, dy = ox - b.x, oy - b.y
        if -(hl + vehicles.HALF_L[o2.kind] + 4.0) < dx * hx + dy * hy < 0.0 and abs(-dx * hy + dy * hx) < hw + vehicles.HALF_W[o2.kind] + 0.2:
            b.so_t = wait * 0.5                               # boxed in behind too: try again in a moment
            return False
    b.so_t = 0.0
    return True
