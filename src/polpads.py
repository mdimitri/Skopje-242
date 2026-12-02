"""Police helicopter pads: one pad (yard first, else the station roof) and one parked blue helicopter per police station.

Built once by Wanted.__init__ (the compounds exist by then).  The helicopters are not hijackable (locked) and are what wanted.py sends
on a 3-star chase; afterwards they fly home and land on the same pad.  A shot-down one is replaced after a few minutes.
Pad geometry (surface, roof deck, stair, cleared props) is Sim._build_pad, the same code the hospital pads use."""
import math

import pyray as rl

import actors
import vehicles
from compounds import _inside, _offset, _seg_d2, _area

R = 6.5                                          # pad radius (the hospital pads are 8)
REPLACE_S = 240.0                                # a destroyed helicopter is replaced after this long (if you are not looking)
MAX_BEAM = 500.0


def _edge_dist(x, y, ring):
    return math.sqrt(min(_seg_d2(x, y, *ring[i - 1], *ring[i]) for i in range(len(ring))))


def _free_ground(w, x, y, r):
    """No building footprint under the pad (centre and rim)."""
    if actors._bld_at(w, x, y) is not None:
        return False
    return all(actors._bld_at(w, x + math.cos(a) * r, y + math.sin(a) * r) is None for a in [i * math.tau / 10 for i in range(10)])


def _yard_site(sim, c):
    """Best open spot inside the fence: clear of the station, the parked vehicles, the gates, booths and the painted emblem."""
    w = sim.w
    inner = _offset(c.ring, R + 1.4)
    if len(inner) < 3 or _area(inner) * _area(c.ring) <= 0 or abs(_area(inner)) < 30.0:
        return None
    xs, ys = [p[0] for p in inner], [p[1] for p in inner]
    bld = c.building
    keep = [(s[0], s[1], R + 2.8) for s in c.spots] + [(g[0], g[1], R + 6.0) for g in c.gates] + [(b[0], b[1], R + 2.0) for b in c.booths] \
        + [(f[0], f[1], R + 3.8) for f in c.flat] + [(p[0], p[1], R + 1.5) for p in c.posts]
    best, step = None, 1.5
    gx = min(xs)
    while gx <= max(xs):
        gy = min(ys)
        while gy <= max(ys):
            if _inside(gx, gy, inner) and (bld is None or (not _inside(gx, gy, bld) and _edge_dist(gx, gy, bld) > R + 1.0)):
                clear = min([math.hypot(gx - kx, gy - ky) - kr for kx, ky, kr in keep] or [99.0])
                if clear >= 0.0 and (best is None or clear > best[0]) and _free_ground(w, gx, gy, R):
                    best = (clear, gx, gy)
            gy += step
        gx += step
    return None if best is None else (best[1], best[2])


def _roof_site(sim, c):
    """The flat-ish middle of the station building: the point farthest from every wall (a deck may overhang a little)."""
    w, ring = sim.w, c.building
    if not ring or len(ring) < 3:
        return None
    mid = (sum(p[0] for p in ring) / len(ring), sum(p[1] for p in ring) / len(ring))
    hit = actors._bld_at(w, *mid)
    if hit is None or hit[1] < w.ground_y(*mid) + 3.0:
        return None
    xs, ys = [p[0] for p in ring], [p[1] for p in ring]
    best, gx = None, min(xs)
    while gx <= max(xs):
        gy = min(ys)
        while gy <= max(ys):
            if _inside(gx, gy, ring):
                d = _edge_dist(gx, gy, ring)
                if best is None or d > best[0]:
                    best = (d, gx, gy)
            gy += 1.2
        gx += 1.2
    if best is None or best[0] < 4.2:
        return None
    return best[1], best[2]


def build(sim):
    """sim.polpads: dicts {x, y, z, roof, heli, dead_t, home_h}; sim.pol_helis follows from it.  Returns the number of pads."""
    sim.polpads = []
    sim.pol_pad_draw = []                        # (x, y, z, roof top or None, r) for the renderer
    cmp_ = getattr(sim, "compounds", None)
    if cmp_ is None:
        return 0
    for c in cmp_.list:
        if c.kind != "police":
            continue
        site = _yard_site(sim, c) or _roof_site(sim, c)
        if site is None:
            continue
        x, y = site
        z, roof_top = sim._build_pad(x, y, R, 19.0)             # (trees round it out to 19 m: their crowns would cover the pad)
        g = c.gates[0] if c.gates else None
        h = math.atan2(g[5], g[4]) if g else 0.0
        pad = {"x": x, "y": y, "z": z, "roof": roof_top, "h": h, "heli": None, "dead_t": 0.0, "station": c.name}
        sim.polpads.append(pad)
        sim.pol_pad_draw.append((x, y, z, roof_top, R))
        _place(sim, pad)
    return len(sim.polpads)


def _place(sim, pad):
    """A fresh parked helicopter on the pad."""
    b = actors.Heli(pad["x"], pad["y"], pad["h"], vehicles.POLHELI, 0)
    b.az = pad["z"] + 0.18
    b.fuel, b.rpm = 1.0, 0.0
    b.police, b.locked, b.service, b.hostile, b.ai_pilot, b.ai_inp = True, True, False, False, False, None
    b.home = pad
    sim.bodies.append(b)
    pad["heli"] = b
    pad["dead_t"] = 0.0
    return b


def parked(sim, b):
    """Is this helicopter sitting on its pad (not flying a chase)?"""
    pad = getattr(b, "home", None)
    return pad is not None and not b.ai_pilot and b.alive and math.hypot(b.x - pad["x"], b.y - pad["y"]) < 3.0


def update(sim, dt):
    """Replace helicopters that were shot down (or lost) after a while, never in view."""
    for pad in getattr(sim, "polpads", ()):
        b = pad["heli"]
        if b is not None and b in sim.bodies and not b.exploded:
            continue
        pad["heli"] = None
        pad["dead_t"] += dt
        if pad["dead_t"] > REPLACE_S:
            fx, fy = sim.focus()[:2]
            if math.hypot(fx - pad["x"], fy - pad["y"]) > 160.0:
                _place(sim, pad)


def draw(sim, in_rect):
    """The pads: blue-grey disc, white ring, white H (on a steel deck when it is on a roof)."""
    V3 = rl.Vector3
    for hx_, hy_, hz_, roof_, r in getattr(sim, "pol_pad_draw", ()):
        if not in_rect(hx_, hy_):
            continue
        if roof_ is not None:
            rl.draw_cube(V3(hx_, (roof_ + hz_) / 2 - 0.3, hy_), 2 * r + 1.0, hz_ - roof_ + 0.6, 2 * r + 1.0, rl.Color(70, 72, 78, 255))
        g_ = hz_ + 0.06
        rl.draw_cylinder(V3(hx_, g_, hy_), r, r, 0.05, 28, rl.Color(54, 66, 100, 255))
        rl.draw_cylinder(V3(hx_, g_ + 0.04, hy_), r - 0.7, r - 0.7, 0.03, 28, rl.Color(236, 236, 240, 255))
        rl.draw_cylinder(V3(hx_, g_ + 0.06, hy_), r - 1.0, r - 1.0, 0.03, 28, rl.Color(54, 66, 100, 255))
        k = r / 8.0
        rl.draw_cube(V3(hx_, g_ + 0.1, hy_), 0.7, 0.04, 3.4 * k, rl.Color(236, 236, 240, 255))
        rl.draw_cube(V3(hx_ - 1.2 * k, g_ + 0.1, hy_), 0.7, 0.04, 3.4 * k, rl.Color(236, 236, 240, 255))
        rl.draw_cube(V3(hx_ - 0.6 * k, g_ + 0.1, hy_), 1.9 * k, 0.04, 0.7, rl.Color(236, 236, 240, 255))


def draw_beams(sim, in_rect, cam=None):
    wd = getattr(sim, "wanted", None)
    b = sim.car if sim.mode == "car" else None
    medical = b is not None and b.kind == vehicles.HELI and b.alive
    if not medical and (wd is None or not wd.units):
        return
    if cam is not None:
        rl.begin_mode_3d(cam)
    try:
        if wd is not None and wd.units:
            _draw_beams(sim, in_rect)
        if medical:
            _draw_medical_beam(sim, in_rect)
    finally:
        if cam is not None:
            rl.end_mode_3d()


def _draw_beams(sim, in_rect):
    """The chase helicopters' tapering searchlights and their soft ground pools."""
    wd = getattr(sim, "wanted", None)
    if wd is None or not wd.units:
        return
    dark = getattr(sim.clock, "dark", 0.0)
    a = int(8 + 72 * dark)
    V3 = rl.Vector3
    import fx
    spot_tex = fx.soft_id()
    rl.begin_blend_mode(rl.BLEND_ADDITIVE)
    rl.rl_draw_render_batch_active()
    rl.rl_disable_depth_mask()                       # the glow must not write depth: it was hiding the hero (and anything drawn after it) inside the cone
    for u in wd.units:
        if u.role != "heli" or u.beam is None or u.body is None or not u.body.alive:
            continue
        b = u.body
        tx, ty, tz, k = u.beam
        if not (in_rect(b.x, b.y) or in_rect(tx, ty)):
            continue
        z0 = (b.az if b.az is not None else tz + 25.0) - 1.1
        start = (b.x, z0, b.y)
        end = (tx, tz + 0.05, ty)
        delta = tuple(v1 - v0 for v0, v1 in zip(start, end))
        length = math.sqrt(sum(v * v for v in delta))
        reaches_ground = length <= MAX_BEAM
        if not reaches_ground:
            scale = MAX_BEAM / length
            end = tuple(v0 + v * scale for v0, v in zip(start, delta))
        segment = tuple(v1 - v0 for v0, v1 in zip(start, end))
        for i in range(8):
            t0, t1 = i / 8.0, (i + 1) / 8.0
            p0 = tuple(v0 + v * t0 for v0, v in zip(start, segment))
            p1 = tuple(v0 + v * t1 for v0, v in zip(start, segment))
            alpha = int(a * k * (1.0 - 0.62 * t0))
            col = rl.Color(255, 250, 215, alpha)
            rl.draw_cylinder_ex(V3(*p0), V3(*p1), 0.12 + 3.28 * t0, 0.12 + 3.28 * t1, 12, col)
        if reaches_ground:
            rl.rl_draw_render_batch_active()
            rl.rl_set_texture(spot_tex)
            rl.rl_begin(rl.RL_QUADS)
            rl.rl_color4ub(255, 250, 220, int((18 + 104 * dark) * k))
            size, h = 4.2, tz + 0.08
            rl.rl_tex_coord2f(0.0, 0.0)
            rl.rl_vertex3f(tx - size, h, ty - size)
            rl.rl_tex_coord2f(1.0, 0.0)
            rl.rl_vertex3f(tx + size, h, ty - size)
            rl.rl_tex_coord2f(1.0, 1.0)
            rl.rl_vertex3f(tx + size, h, ty + size)
            rl.rl_tex_coord2f(0.0, 1.0)
            rl.rl_vertex3f(tx - size, h, ty + size)
            rl.rl_end()
            rl.rl_draw_render_batch_active()
            rl.rl_set_texture(0)
    rl.end_blend_mode()
    rl.rl_draw_render_batch_active()
    rl.rl_enable_depth_mask()


def _draw_medical_beam(sim, in_rect):
    """The medical helicopter's dim, player-aimed night searchlight."""
    b = sim.car if sim.mode == "car" else None
    dark = getattr(sim.clock, "dark", 0.0)
    if b is None or b.kind != vehicles.HELI or not b.alive or dark <= 0.02:
        return
    start = (b.x, (b.az if b.az is not None else sim.w.ground_y(b.x, b.y) + 25.0) - 1.1, b.y)
    pitch = max(0.10, min(1.05, getattr(b, "spot_pitch", 0.28)))
    yaw = b.h + getattr(b, "spot_yaw", 0.0)
    dx, dz = math.cos(yaw) * math.cos(pitch), math.sin(yaw) * math.cos(pitch)
    dy = -math.sin(pitch)
    end = tuple(start[i] + (dx, dy, dz)[i] * MAX_BEAM for i in range(3))
    reaches_surface = False
    for d in range(8, int(MAX_BEAM) + 1, 8):
        x, y, z = start[0] + dx * d, start[1] + dy * d, start[2] + dz * d
        ground = sim.w.ground_y(x, z)
        roof = actors._bld_top(sim.w, x, z)
        surface = max(ground, roof if roof is not None else ground)
        if y <= surface + 0.1:
            end = (x, surface + 0.05, z)
            reaches_surface = True
            break
    if not (in_rect(b.x, b.y) or in_rect(end[0], end[2])):
        return
    a = int((8 + 72 * dark) * 0.7)                        # 70% of the police searchlight strength
    V3 = rl.Vector3
    rl.begin_blend_mode(rl.BLEND_ADDITIVE)
    rl.rl_draw_render_batch_active()
    rl.rl_disable_depth_mask()
    delta = tuple(v1 - v0 for v0, v1 in zip(start, end))
    for i in range(8):
        t0, t1 = i / 8.0, (i + 1) / 8.0
        p0 = tuple(v0 + v * t0 for v0, v in zip(start, delta))
        p1 = tuple(v0 + v * t1 for v0, v in zip(start, delta))
        alpha = int(a * (1.0 - 0.62 * t0))
        rl.draw_cylinder_ex(V3(*p0), V3(*p1), 0.12 + 3.28 * t0, 0.12 + 3.28 * t1, 12,
                            rl.Color(255, 250, 215, alpha))
    if reaches_surface:
        import fx
        rl.rl_draw_render_batch_active()
        rl.rl_set_texture(fx.soft_id())
        rl.rl_begin(rl.RL_QUADS)
        rl.rl_color4ub(255, 250, 220, int((18 + 104 * dark) * 0.7))
        x, h, z = end[0], end[1] + 0.03, end[2]
        size = 4.2
        rl.rl_tex_coord2f(0.0, 0.0)
        rl.rl_vertex3f(x - size, h, z - size)
        rl.rl_tex_coord2f(1.0, 0.0)
        rl.rl_vertex3f(x + size, h, z - size)
        rl.rl_tex_coord2f(1.0, 1.0)
        rl.rl_vertex3f(x + size, h, z + size)
        rl.rl_tex_coord2f(0.0, 1.0)
        rl.rl_vertex3f(x - size, h, z + size)
        rl.rl_end()
        rl.rl_draw_render_batch_active()
        rl.rl_set_texture(0)
    rl.end_blend_mode()
    rl.rl_draw_render_batch_active()
    rl.rl_enable_depth_mask()


def draw_roadblocks(sim, in_rect):
    """Raised tire spikes and wanted-level barricades, fitted to the road surface."""
    wd = getattr(sim, "wanted", None)
    if wd is None or not wd.units:
        return
    V3 = rl.Vector3
    rl.begin_blend_mode(rl.BLEND_ALPHA)
    rl.rl_draw_render_batch_active()
    rl.rl_disable_depth_mask()
    for u in wd.units:
        if u.role != "block":
            continue
        spike = getattr(u, "spike", None)
        if spike is not None and in_rect(spike[0], spike[1]):
            sx, sy, ex, ey, width, away = spike
            nx, ny = -ey, ex
            h = sim.w.level(sx, sy, float("inf"))
            rl.rl_push_matrix()
            rl.rl_translatef(sx, h + 0.08, sy)
            rl.rl_rotatef(math.degrees(math.atan2(-ny, nx)), 0.0, 1.0, 0.0)
            rl.draw_cube(V3(0, 0, 0), width, 0.12, 0.52, rl.Color(42, 48, 54, 255))
            rl.rl_pop_matrix()
            teeth = max(3, int(width / 0.7))
            rl.rl_draw_render_batch_active()
            rl.rl_begin(rl.RL_TRIANGLES)
            rl.rl_color4ub(192, 198, 202, 255)
            for i in range(teeth):
                off = ((i + 0.5) / teeth - 0.5) * width
                cx, cy = sx + nx * off, sy + ny * off
                half = min(0.17, width / teeth * 0.38)
                points = ((cx - nx * half, h + 0.14, cy - ny * half),
                          (cx + nx * half, h + 0.14, cy + ny * half),
                          (cx + ex * away * 0.16, h + 0.31, cy + ey * away * 0.16))
                for px, ph, py in points:
                    rl.rl_vertex3f(px, ph, py)
            rl.rl_end()
            rl.rl_draw_render_batch_active()
        for bx, by, ex, ey, width in getattr(u, "barricades", ()):
            if not in_rect(bx, by):
                continue
            nx, ny = -ey, ex
            h = sim.w.level(bx, by, float("inf"))
            segments = max(2, int(math.ceil(width / 1.1)))
            seg_w = width / segments + 0.04
            angle = math.degrees(math.atan2(-ny, nx))
            for i in range(segments):
                off = ((i + 0.5) / segments - 0.5) * width
                cx, cz = bx + nx * off, by + ny * off
                col = rl.Color(230, 46, 34, 255) if i % 2 == 0 else rl.Color(240, 240, 234, 255)
                for height in (0.55, 1.02):
                    rl.rl_push_matrix()
                    rl.rl_translatef(cx, h + height, cz)
                    rl.rl_rotatef(angle, 0.0, 1.0, 0.0)
                    rl.draw_cube(V3(0, 0, 0), seg_w, 0.24, 0.2, col)
                    rl.rl_pop_matrix()
    rl.rl_draw_render_batch_active()
    rl.rl_enable_depth_mask()
    rl.end_blend_mode()
