"""HUD: speed/health, stats, minimap, full map, floating slang labels, banners, streaming bar."""
from texts import TXT
import math
import numpy as np
import random
import time

import pyray as rl
import raylib as RL
import font   # noqa: E402

_MM_RING = tuple((math.cos(i * math.tau / 24), math.sin(i * math.tau / 24)) for i in range(25))
_BIG_SHADOW = rl.Color(0, 0, 0, 200)
_LABEL_GRID_CACHE = {"key": None, "grid": None, "lands": None}

import slang
import maplegend
import hudkit as hk
import wantedhud
import weaponart
import fieldgear
import vehicles
from actors import CAR_NAMES, WEAPONS
from geo import project

WEALTH_GOAL = 10_000_000
DEATH_REASONS = {"shot": "hud.0025", "car": "hud.0026", "drown": "hud.0027", "fall": "hud.0028",
                 "boom": "hud.0029", "barbed": "hud.0030"}

_A = 110                             # faint
POI_COL = {"shop": rl.Color(180, 90, 200, _A), "food": rl.Color(240, 140, 40, _A), "cafe": rl.Color(150, 100, 60, _A),
           "sight": rl.Color(220, 60, 120, _A), "money": rl.Color(60, 160, 80, _A), "health": rl.Color(230, 40, 40, _A),
           "school": rl.Color(60, 110, 220, _A), "hotel": rl.Color(90, 90, 160, _A), "play": rl.Color(120, 200, 80, _A),
           "worship": rl.Color(200, 170, 40, _A), "public": rl.Color(80, 80, 90, _A), "fuel": rl.Color(30, 30, 30, _A),
           "sport": rl.Color(40, 170, 170, _A), "culture": rl.Color(170, 40, 170, _A), "market": rl.Color(250, 200, 40, _A),
           "transport": rl.Color(40, 60, 200, _A), "night": rl.Color(140, 20, 160, _A), "police": rl.Color(20, 40, 140, _A)}


def build_labels(world, seed=5):
    """Shop signs and graffiti pinned to buildings + landmark names. -> [(text, x, y_height, z, kind)]"""
    rng = random.Random(seed)
    out = []
    B = world.buildings
    if B:
        idx = list(range(len(B)))
        rng.shuffle(idx)
        shops = graf = 0
        for i in idx:
            b = B[i]
            x0, y0, x1, y1 = b["bb"]
            cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
            if abs(cx) > world.hx - 30 or abs(cy) > world.hy - 30:
                continue
            if 120 < b["area"] < 2500 and shops < 420:
                out.append((rng.choice(slang.SHOP_NAMES), cx, b["h"] + 0.5, cy, "shop"))
                shops += 1
            elif b["area"] < 220 and graf < 260:
                out.append((rng.choice(slang.GRAFFITI), cx, b["h"] + 0.5, cy, "graf"))
                graf += 1
            if shops >= 420 and graf >= 260:
                break
    for name, lat, lon, note in slang.LANDMARKS:
        x, y = project(lat, lon)
        if abs(x) < world.hx and abs(y) < world.hy:
            out.append((name + " - " + note, x, 30.0, y, "land"))
    out.append((TXT("hud.0001"), 0.0, 30.0, world.hy - 60, "land"))
    return out


def draw_players(sim, cam, sw, sh):
    """Multiplayer: a name over every other player on screen; a semi-transparent arrow at the screen edge towards those off screen."""
    mpv = getattr(sim, "mp_view", None)
    if not mpv:
        return
    fx, fy = sim.focus()[:2]
    for q in mpv["players"]:
        height = (q.get("z") or sim.w.ground_y(q["x"], q["y"])) + 2.6
        eye, target = cam.position, cam.target
        front = ((q["x"] - eye.x) * (target.x - eye.x) + (height - eye.y) * (target.y - eye.y)
                 + (q["y"] - eye.z) * (target.z - eye.z)) > 0
        sp = rl.get_world_to_screen(rl.Vector3(q["x"], height, q["y"]), cam) if front else None
        col = rl.Color(*q["color"], 255)
        d = math.hypot(q["x"] - fx, q["y"] - fy)
        if front and 30 < sp.x < sw - 30 and 30 < sp.y < sh - 30:
            wpx = font.measure_text(q["name"], 20, True)
            rl.draw_rectangle_rounded(rl.Rectangle(sp.x - wpx / 2 - 8, sp.y - 24, wpx + 16, 26), 0.35, 5, rl.Color(10, 10, 14, 170))
            font.draw_text(q["name"], int(sp.x - wpx / 2), int(sp.y - 22), 20, col, bold=True)
            if q.get("talk"):                                   # voice chat: speaking bubble with pulsing waves
                bx, by = sp.x + wpx / 2 + 16, sp.y - 11
                rl.draw_circle(int(bx), int(by), 9, rl.Color(90, 220, 110, 230))
                ph = (time.monotonic() * 3) % 1
                for k in (0, 1):
                    rr = 12 + (k + ph) * 6
                    rl.draw_circle_lines(int(bx), int(by), rr, rl.Color(90, 220, 110, int(180 * (1 - (k + ph) / 2))))
            continue
        cx, cy = sw / 2, sh / 2
        dx, dy = waypoint_screen_dir(cam, q["x"] - fx, q["y"] - fy)
        if eye.y <= target.y and (eye.x != target.x or eye.z != target.z):
            # A level or upward camera collapses or reverses the ground projection.
            vx, vz = target.x - eye.x, target.z - eye.z
            gx, gz = q["x"] - fx, q["y"] - fy
            dx, dy = vx * gz - vz * gx, -vx * gx - vz * gz
        a = math.atan2(dy, dx)
        k = min((sw / 2 - 50) / (abs(math.cos(a)) + 1e-6), (sh / 2 - 50) / (abs(math.sin(a)) + 1e-6))
        ax, ay = cx + math.cos(a) * k, cy + math.sin(a) * k
        tip = rl.Vector2(ax + math.cos(a) * 22, ay + math.sin(a) * 22)
        l_ = rl.Vector2(ax + math.cos(a + 2.5) * 20, ay + math.sin(a + 2.5) * 20)
        r_ = rl.Vector2(ax + math.cos(a - 2.5) * 20, ay + math.sin(a - 2.5) * 20)
        fill, edge = rl.Color(*q["color"], 150), rl.Color(255, 255, 255, 170)
        rl.draw_triangle(tip, r_, l_, fill)
        rl.draw_triangle_lines(tip, r_, l_, edge)
        lab = "%s  %d м" % (q["name"], int(d))
        wpx = font.measure_text(lab, 16)
        lx = max(8, min(sw - wpx - 8, ax - math.cos(a) * (34 + wpx / 2) - wpx / 2))
        ly = max(8, min(sh - 26, ay - math.sin(a) * 40 - 8))
        font.draw_text(lab, int(lx) + 1, int(ly) + 1, 16, rl.Color(0, 0, 0, 160))
        font.draw_text(lab, int(lx), int(ly), 16, rl.Color(*q["color"], 190))


def _draw_network(network, x, y, width):
    history, window, (ping, route) = network
    now = time.monotonic()
    start = now - window
    points = list(history)
    while len(points) > 1 and points[1][0] <= start:
        points.pop(0)
    if points[0][0] < start:
        t0, rx0, tx0 = points.pop(0)
        t1, rx1, tx1 = points[0] if points else (now, rx0, tx0)
        k = (start - t0) / (t1 - t0)
        points.insert(0, (start, rx0 + (rx1 - rx0) * k, tx0 + (tx1 - tx0) * k))
    _, rx, tx = points[-1]
    points.append((now, rx, tx))
    peak = max(1.0, max(max(r, s) for _, r, s in points))
    order = 10 ** math.floor(math.log10(peak))
    scale = next(order * n for n in (1, 2, 5, 10) if order * n >= peak)
    right = x + width - 8
    left, plot_right, top, bottom = x + 8, right - 22, y + 20, y + 46
    rl.draw_rectangle_rounded(rl.Rectangle(x, y, width, 64), .18, 5, rl.Color(10, 14, 20, 182))
    grid = rl.Color(185, 205, 226, 45)
    for gy in (top, (top + bottom) // 2, bottom):
        rl.draw_line(left, gy, plot_right, gy, grid)
    rl.draw_line((left + plot_right) // 2, top, (left + plot_right) // 2, bottom, grid)
    for i, arrow, col in ((1, "↓", (93, 218, 231)), (2, "↑", (255, 188, 103))):
        trace = [(left + (sample[0] - start) * (plot_right - left) / window,
                  bottom - sample[i] * (bottom - top) / scale) for sample in points]
        strip = rl.ffi.new("Vector2[]", [point for px, py in trace for point in ((px, py), (px, bottom))])
        rl.draw_triangle_strip(rl.ffi.cast("Vector2 *", strip), len(strip), rl.Color(*col, 84))
        stroke = rl.Color(*col, 235)
        for a, b in zip(trace, trace[1:]):
            rl.draw_line_v(rl.Vector2(*a), rl.Vector2(*b), stroke)
        label = f"{arrow} {points[-1][i]:.1f}"
        font.draw_text(label, left if i == 1 else x + 63, y + 3, 12, rl.Color(*col, 255))
    dim = rl.Color(198, 214, 231, 224)
    for label, yy, size in (("KB/s", y + 3, 11), (f"{scale:g}", top - 4, 10)):
        font.draw_text(label, right - font.measure_text(label, size), yy, size, dim)
    limit = right
    if route:
        label, rgb = route
        ping_text = f"{round(ping)} мс" if ping is not None else "—"
        size = 11 if font.measure_text(label + "  " + ping_text, 11) <= right - left else 9
        ping_x = right - font.measure_text(ping_text, size)
        limit = ping_x - 6 - font.measure_text(label, size)
        font.draw_text(label, limit, y + 49, size, rl.Color(*rgb, 255))
        font.draw_text(ping_text, ping_x, y + 49, size, dim)
    span = f"{window:g} с"
    if left + font.measure_text(span, 11) + 6 <= limit:
        font.draw_text(span, left, y + 49, 11, dim)


def waypoint_screen_dir(cam, gx, gz):
    """Screen direction (x right, y down) of a ground-plane offset (gx, gz) from the camera target; independent of perspective flips."""
    fv = (cam.target.x - cam.position.x, cam.target.y - cam.position.y, cam.target.z - cam.position.z)
    u = (cam.up.x, cam.up.y, cam.up.z)
    r = (fv[1] * u[2] - fv[2] * u[1], fv[2] * u[0] - fv[0] * u[2], fv[0] * u[1] - fv[1] * u[0])           # right = forward x up
    t = (r[1] * fv[2] - r[2] * fv[1], r[2] * fv[0] - r[0] * fv[2], r[0] * fv[1] - r[1] * fv[0])           # true up = right x forward
    nr, nt = math.sqrt(sum(v * v for v in r)) or 1.0, math.sqrt(sum(v * v for v in t)) or 1.0
    r, t = tuple(v / nr for v in r), tuple(v / nt for v in t)
    sx = gx * r[0] + gz * r[2]
    sy = -(gx * t[0] + gz * t[2])
    return (sx, sy) if (sx or sy) else (gx, gz)


def draw_escape_markers(sim, cam, sw, sh):
    """A pulsing pin above the foot of each fire escape within 45 m (and above its roof end): "F" climbs / climbs down."""
    import escride
    if sim.walker is None and sim.mode != "car":
        return
    fx, fy = sim.focus()[:2]
    pul = 0.5 + 0.5 * math.sin(rl.get_time() * 4.0)
    for s in escride.near(sim, fx, fy, 45.0):
        pts = s["path"]
        for end, up in ((0, True), (-1, False)):
            x, y, h = pts[end]
            d = math.hypot(x - fx, y - fy)
            if d > 45.0:
                continue
            sp = rl.get_world_to_screen(rl.Vector3(x, h + 2.4 + 0.25 * pul, y), cam)
            if not (10 < sp.x < sw - 10 and 10 < sp.y < sh - 10):
                continue
            near_ = d < escride.REACH
            col = rl.Color(255, 214, 40, 255) if near_ else rl.Color(255, 214, 40, 150)
            r = 17 if near_ else 13
            rl.draw_circle(int(sp.x), int(sp.y), r + 3, rl.Color(0, 0, 0, 150))
            rl.draw_circle(int(sp.x), int(sp.y), r, col)
            tri = (rl.Vector2(sp.x, sp.y - r * 0.6), rl.Vector2(sp.x - r * 0.55, sp.y + r * 0.35), rl.Vector2(sp.x + r * 0.55, sp.y + r * 0.35)) if up else \
                  (rl.Vector2(sp.x, sp.y + r * 0.6), rl.Vector2(sp.x + r * 0.55, sp.y - r * 0.35), rl.Vector2(sp.x - r * 0.55, sp.y - r * 0.35))
            rl.draw_triangle(*tri, rl.Color(30, 30, 34, 255))
            rl.draw_triangle(tri[0], tri[2], tri[1], rl.Color(30, 30, 34, 255))
            if near_:
                font.draw_text("F", int(sp.x - 5), int(sp.y - r - 24), 20, rl.WHITE, bold=True)


def draw_gate_markers(sim, cam, sw, sh, reach):
    """Police / barracks gates: the same pulsing pin as the fire escapes, with an "i" (walk up: the 1-4 menu)."""
    cp = getattr(sim, "compounds", None)
    if cp is None or not cp.places or sim.mode != "foot" or sim.walker is None:
        return
    fx, fy = sim.focus()[:2]
    pul = 0.5 + 0.5 * math.sin(rl.get_time() * 4.0)
    for x, y, _cat, _nm in cp.places:
        d = math.hypot(x - fx, y - fy)
        if d > 45.0:
            continue
        sp = rl.get_world_to_screen(rl.Vector3(x, sim.w.ground_y(x, y) + 2.4 + 0.25 * pul, y), cam)
        if not (10 < sp.x < sw - 10 and 10 < sp.y < sh - 10):
            continue
        near_ = d < reach
        r = 17 if near_ else 13
        rl.draw_circle(int(sp.x), int(sp.y), r + 3, rl.Color(0, 0, 0, 150))
        rl.draw_circle(int(sp.x), int(sp.y), r, rl.Color(255, 214, 40, 255 if near_ else 150))
        rl.draw_circle(int(sp.x), int(sp.y - r * 0.45), max(2, r * 0.14), rl.Color(30, 30, 34, 255))
        rl.draw_rectangle(int(sp.x - r * 0.12), int(sp.y - r * 0.2), max(3, int(r * 0.24)), int(r * 0.75), rl.Color(30, 30, 34, 255))


def draw_waypoint(hud, sim, cam, sw, sh, mission=False, freeroam=False):
    """Navigation waypoint: directional arrow (pin when on screen) with distance.
    Mission and freeroam-mission arrows stay within 70% of the screen center and never touch screen edges."""
    if freeroam:
        target = sim.missions.nearest_offer(sim.focus()[:2]) if getattr(sim, "missions", None) is not None else None
    else:
        if mission and getattr(sim, "missions", None) is not None and sim.missions.in_search_zone(sim.focus()[:2]):
            return
        target = sim.missions.destination() if mission else hud.wp
    if not target:
        return
    fx, fy = sim.focus()[:2]
    tx, ty = target[:2]
    d = math.hypot(tx - fx, ty - fy)
    if not mission and not freeroam and d < 50:
        hud.wp = None
        hud.set_banner("Стигна на одредиште", 3.0)
        return
    lab = "%d м" % d if d < 1000 else "%.1f км" % (d / 1000)
    if freeroam:
        rgb = (255, 178, 40)
        hi = rl.Color(255, 224, 110, 255)
        lo = rl.Color(232, 130, 18, 255)
        sc = 0.65
    elif mission:
        rgb = (247, 58, 191)
        hi = rl.Color(255, 156, 229, 255)
        lo = rl.Color(211, 38, 156, 255)
        sc = 1.0
    else:
        rgb = (40, 160, 255)
        hi = rl.Color(90, 200, 255, 255)
        lo = rl.Color(30, 120, 230, 255)
        sc = 1.0
    col = rl.Color(*rgb, 255)
    target_height = sim.w.ground_y(tx, ty) + 3.0
    sp = rl.get_world_to_screen(rl.Vector3(tx, target_height, ty), cam)
    front = ((tx - cam.position.x) * (cam.target.x - cam.position.x)
             + (ty - cam.position.z) * (cam.target.z - cam.position.z)
             + (target_height - cam.position.y) * (cam.target.y - cam.position.y)) > 0
    if not mission and not freeroam:
        hud.wp_t += rl.get_frame_time()
    in_x = (0.15 * sw < sp.x < 0.85 * sw) if (mission or freeroam) else (30 < sp.x < sw - 30)
    in_y = (0.15 * sh < sp.y < 0.85 * sh) if (mission or freeroam) else (30 < sp.y < sh - 30)
    if (mission or freeroam or hud.wp_t > 2.2) and in_x and in_y and front:
        if freeroam and d <= 43.0:
            return                                              # world_icons already draws the mission start star nearby
        if mission or freeroam:
            rl.draw_circle_gradient(rl.Vector2(sp.x, sp.y - 13 * sc), 30 * sc, rl.Color(*rgb, 100), rl.BLANK)
        rl.draw_triangle(rl.Vector2(sp.x, sp.y), rl.Vector2(sp.x + 12 * sc, sp.y - 26 * sc),
                         rl.Vector2(sp.x - 12 * sc, sp.y - 26 * sc), col)
        fsz = max(13, int(round(18 * sc)))
        font.draw_text(lab, int(sp.x - font.measure_text(lab, fsz, True) / 2), int(sp.y - 48 * sc), fsz, rl.WHITE, bold=True)
        return
    cx, cy = sw / 2, sh / 2
    dx, dy = waypoint_screen_dir(cam, tx - cam.target.x, ty - cam.target.z)
    a = math.atan2(dy, dx)
    if mission or freeroam:
        max_rx = max(20.0, sw * 0.5 * 0.70 - 34.0 * sc)
        max_ry = max(20.0, sh * 0.5 * 0.70 - 34.0 * sc)
        k = min(max_rx / (abs(math.cos(a)) + 1e-6), max_ry / (abs(math.sin(a)) + 1e-6))
    else:
        k = min((sw / 2 - 60) / (abs(math.cos(a)) + 1e-6), (sh / 2 - 60) / (abs(math.sin(a)) + 1e-6))
    pr = 1.0 if (mission or freeroam) else min(1.0, hud.wp_t / 2.0)
    pr = pr * pr * (3 - 2 * pr)                          # eases out from the screen centre to the edge: GPS is on, this way
    ax, ay = cx + math.cos(a) * k * pr, cy + math.sin(a) * k * pr
    pul = (1.0 + 0.08 * math.sin(rl.get_time() * 5.0)) * sc
    ca, sa = math.cos(a), math.sin(a)

    def P(f, sd, ox=0.0, oy=0.0):                       # point f ahead / sd to the right of the arrow centre, in px
        return rl.Vector2(ax + ox + (ca * f - sa * sd) * pul, ay + oy + (sa * f + ca * sd) * pul)

    for rr, al in ((40, 30), (30, 45)):                 # soft glow
        rl.draw_circle(int(ax), int(ay), rr * pul, rl.Color(*rgb, al))

    def chevron(ox, oy, c1, c2):
        tip, wr, nt, wl = P(30, 0, ox, oy), P(-18, 22, ox, oy), P(-6, 0, ox, oy), P(-18, -22, ox, oy)
        for u, v, w, c in ((tip, wr, nt, c1), (tip, nt, wl, c2)):      # lit half, shaded half (both windings: no culling surprises)
            rl.draw_triangle(u, v, w, c)
            rl.draw_triangle(u, w, v, c)
        return tip, wr, nt, wl

    chevron(3 * sc, 4 * sc, rl.Color(0, 0, 0, 130), rl.Color(0, 0, 0, 130))
    tip, wr, nt, wl = chevron(0, 0, hi, lo)
    for p0, p1 in ((tip, wr), (wr, nt), (nt, wl), (wl, tip)):
        rl.draw_line_ex(p0, p1, max(1.4, 2.0 * sc), rl.Color(255, 255, 255, 235))
    fsz = max(13, int(round(18 * sc)))
    wpx = font.measure_text(lab, fsz, True)
    pad_m = 46 * sc
    lx = max(14, min(sw - wpx - 14, ax - ca * (pad_m + wpx / 2) - wpx / 2))
    ly = max(10, min(sh - 34, ay - sa * (50 * sc) - fsz * 0.65))
    rl.draw_rectangle_rounded(rl.Rectangle(lx - 7, ly - 3, wpx + 14, fsz + 8), 0.5, 6, rl.Color(10, 24, 50, 200))
    font.draw_text(lab, int(lx), int(ly), fsz, rl.WHITE, bold=True)


def draw_labels(labels, cam, fx, fy, sw, sh):
    key = (id(labels), len(labels))
    if _LABEL_GRID_CACHE["key"] != key:
        grid = {}
        lands = []
        for lb in labels:
            if lb[4] == "land":
                lands.append(lb)
            else:
                grid.setdefault((int(lb[1] // 80), int(lb[3] // 80)), []).append(lb)
        _LABEL_GRID_CACHE["key"] = key
        _LABEL_GRID_CACHE["grid"] = grid
        _LABEL_GRID_CACHE["lands"] = lands
    grid, lands = _LABEL_GRID_CACHE["grid"], _LABEL_GRID_CACHE["lands"]
    near = []
    for lb in lands:
        d2 = (lb[1] - fx) ** 2 + (lb[3] - fy) ** 2
        if d2 < 260 ** 2:
            near.append((d2, lb))
    cx0, cy0 = int(fx // 80), int(fy // 80)
    for gx in (cx0 - 1, cx0, cx0 + 1):
        for gy in (cy0 - 1, cy0, cy0 + 1):
            for lb in grid.get((gx, gy), ()):
                d2 = (lb[1] - fx) ** 2 + (lb[3] - fy) ** 2
                if d2 < 75 ** 2:
                    near.append((d2, lb))
    near.sort(key=lambda a: a[0])
    used = []
    for d2, (text, x, y, z, kind) in near[:40]:
        sp = rl.get_world_to_screen(rl.Vector3(x, y, z), cam)
        if not (10 < sp.x < sw - 10 and 10 < sp.y < sh - 10):
            continue
        size = 22 if kind == "land" else (14 if kind.startswith("poi:") else 16)
        wpx = font.measure_text(text, size)
        r = (sp.x - wpx / 2, sp.y, wpx, size)
        if any(abs(r[0] - u[0]) < (r[2] + u[2]) / 2 + 4 and abs(r[1] - u[1]) < size + 4 for u in used):
            continue
        used.append(r)
        fade = 1.0 if kind == "land" else max(0.0, min(1.0, (75 - math.sqrt(d2)) / 30))
        a = int(235 * fade)
        px, py = int(r[0]), int(r[1])
        if kind == "shop":
            rl.draw_rectangle_rounded(rl.Rectangle(px - 6, py - 3, wpx + 12, size + 6), 0.3, 5, rl.Color(250, 214, 80, int(a * 0.92)))
            font.draw_text(text, px, py, size, rl.Color(40, 30, 10, a))
        elif kind.startswith("poi:"):                              # shop / café / school ... name tag
            c = POI_COL.get(kind[4:], POI_COL["shop"])
            rl.draw_rectangle_rounded(rl.Rectangle(px - 5, py - 2, wpx + 10, size + 4), 0.3, 5, rl.Color(250, 250, 246, int(a * 0.85)))
            rl.draw_rectangle(px - 5, py - 2, 4, size + 4, rl.Color(c.r, c.g, c.b, a))
            font.draw_text(text, px, py, size, rl.Color(30, 30, 34, a))
        elif kind == "graf":
            font.draw_text(text, px + 1, py + 1, size, rl.Color(0, 0, 0, int(a * 0.7)))
            font.draw_text(text, px, py, size, rl.Color(255, 90, 170, a))
        else:
            rl.draw_rectangle_rounded(rl.Rectangle(px - 8, py - 4, wpx + 16, size + 8), 0.3, 5, rl.Color(20, 40, 90, int(a * 0.85)))
            font.draw_text(text, px, py, size, rl.Color(255, 255, 255, a))


class Hud:
    def __init__(self, world, overview, ov_size):
        self.w = world
        self.ov = overview
        self.N = ov_size
        self.banner = ("", 0.0)
        self.tip_t = 0.0
        self.tip = ""
        self.markers = []            # (name, x, y) neighbourhoods drawn on the big map
        self._poi_key, self._poi_xy = None, None
        self.sites = []              # map legend sites (maplegend.build)
        self.pois = []               # [x, y, category, name] faint points of interest (data/osm/map_pois.json)
        self.radio_logo = None        # texture of the station's logo image, drawn left of the radio line
        self.radio_keys = ""          # key hint under the radio line
        self.radio_line = ""          # car radio station / song, drawn in the vehicle panel
        self.place = ("", "", 0.0)   # neighbourhood tooltip: title, line, seconds left
        self.debug = False           # settings "debug": the map menu offers teleporting
        self.wp = None               # navigation waypoint (x, y) in metres, or None
        self.sel = None              # point picked on the big map (x, y), shows the magnifier + menu
        self._drag = False
        self._menu_rect = None
        self.wp_t = 9.0              # seconds since the waypoint was set (drives the centre-to-edge arrow animation)
        self.act = None              # ("teleport", x, y) requested from the map menu, read by main

    def set_banner(self, text, secs=3.0):
        self.banner = (text, max(secs * 1.3, 1.4 + len(text) * 0.075))

    def set_place(self, name, line, secs=5.0):
        self.place = (name, line, max(secs * 1.3, 1.6 + len(line or name) * 0.075))
        self.place_t0 = self.place[2]

    def update(self, dt):
        t, s = self.banner
        self.banner = (t, s - dt) if s > 0 else ("", 0.0)
        n, l, ps = self.place
        self.place = (n, l, ps - dt) if ps > 0 else ("", "", 0.0)

    @staticmethod
    def _big(text, x, y, size, col):
        """Text with a dark outline so money / health / weapon stay readable on any ground."""
        for ox, oy in ((-2, 0), (2, 0), (0, -2), (0, 2), (2, 2)):
            font.draw_text(text, x + ox, y + oy, size, _BIG_SHADOW)
        font.draw_text(text, x, y, size, col)

    HELI_TIPS = (("Space", "искачи"), ("Shift", "спушти / слетај"), ("W / S", "напред / назад"), ("A / D", "сврти"),
                 ("F", "излези (само на земја)"))

    def _heli_tips(self, sim, sw, sh):
        """Flight controls, always on the left while you fly; rotor and altitude under them."""
        c = sim.car
        x, y, rh = 14, int(sh * 0.36), 30
        tips = self.HELI_TIPS
        n = len(tips)
        y = min(y, sh - 170 - 8 - (n * rh + 62))  # leave room for the vehicle panel below
        rl.draw_rectangle_rounded(rl.Rectangle(x - 6, y - 40, 300, 40 + n * rh + 62), 0.08, 6, rl.Color(10, 10, 14, 170))
        font.draw_text("Хеликоптер", x + 4, y - 32, 22, rl.Color(255, 230, 90, 255), bold=True)
        for i, (k, v) in enumerate(tips):
            yy = y + i * rh
            rl.draw_rectangle_rounded(rl.Rectangle(x + 2, yy, 74, 24), 0.3, 4, rl.Color(60, 62, 70, 255))
            kw = font.measure_text(k, 17)
            font.draw_text(k, x + 39 - kw // 2, yy + 3, 17, rl.WHITE)
            font.draw_text(v, x + 86, yy + 3, 18, rl.Color(230, 230, 230, 255))
        yy = y + n * rh + 6
        g = sim.w.ground_y(c.x, c.y)
        alt = max(0.0, (c.az if c.az is not None else g) - g)
        rpm = int(c.rpm * 100)
        font.draw_text(f"Ротор {rpm}%" + ("  (се врти, почекај)" if rpm < 85 else ""), x + 4, yy, 18,
                       rl.Color(140, 230, 140, 255) if rpm >= 85 else rl.Color(255, 190, 90, 255))
        font.draw_text(f"Висина {alt:.0f} м", x + 4, yy + 24, 18, rl.Color(230, 230, 230, 255))

    BTR_TIPS = (("W / S", "напред / назад"), ("A / D", "вртење на тркалата"), ("Shift+A/D", "врти ја куполата"),
                ("Ctrl", "пукај (30 мм)"), ("Space", "рачна кочница"), ("F", "излези"))

    def _btr_tips(self, sim, sw, sh):
        """БТР-80 controls, on the left while you drive it (like the helicopter's), ammo and turret under them."""
        c = sim.car
        x, y, rh = 14, int(sh * 0.36), 30
        n = len(self.BTR_TIPS)
        y = min(y, sh - 204 - 8 - (n * rh + 62))  # leave room for the vehicle panel below
        rl.draw_rectangle_rounded(rl.Rectangle(x - 6, y - 40, 320, 40 + n * rh + 62), 0.08, 6, rl.Color(10, 10, 14, 170))
        font.draw_text("БТР-80", x + 4, y - 32, 22, rl.Color(255, 230, 90, 255), bold=True)
        for i, (k, v) in enumerate(self.BTR_TIPS):
            yy = y + i * rh
            rl.draw_rectangle_rounded(rl.Rectangle(x + 2, yy, 94, 24), 0.3, 4, rl.Color(60, 62, 70, 255))
            kw = font.measure_text(k, 17)
            font.draw_text(k, x + 49 - kw // 2, yy + 3, 17, rl.WHITE)
            font.draw_text(v, x + 106, yy + 3, 18, rl.Color(230, 230, 230, 255))
        yy = y + n * rh + 6
        font.draw_text(f"Муниција {getattr(c, 'ammo', 0)} / 300", x + 4, yy, 18, rl.Color(255, 230, 140, 255))
        font.draw_text(f"Купола {math.degrees(getattr(c, 'turret', 0.0)):+.0f}°", x + 4, yy + 24, 18, rl.Color(230, 230, 230, 255))

    def _heli_mark(self, qx, qy, r, fs):
        """Medical helicopter on the map: white disc, red ring, red H."""
        rl.draw_circle(int(qx), int(qy), r + 2, rl.Color(200, 30, 36, 255))
        rl.draw_circle(int(qx), int(qy), r, rl.Color(250, 250, 252, 255))
        font.draw_text("H", int(qx - fs * 0.3), int(qy - fs * 0.5), fs, rl.Color(200, 30, 36, 255))

    def map_rect(self, sw, sh):
        """Big map rectangle (x, y, w, h), keeping the world's aspect ratio."""
        mw = sw - 80
        mh = int(mw * self.w.hy / self.w.hx)
        if mh > sh - 80:
            mh = sh - 80
            mw = int(mh * self.w.hx / self.w.hy)
        return (sw - mw) // 2, (sh - mh) // 2, mw, mh

    def map_pick(self, sw, sh):
        """Mouse click on the big map -> world (x, y) in metres, else None."""
        if not rl.is_mouse_button_pressed(rl.MOUSE_BUTTON_LEFT):
            return None
        mx, my, mw, mh = self.map_rect(sw, sh)
        m = rl.get_mouse_position()
        if mx <= m.x <= mx + mw and my <= m.y <= my + mh:
            return (m.x - mx) / mw * 2 * self.w.hx - self.w.hx, (m.y - my) / mh * 2 * self.w.hy - self.w.hy
        return None

    def _map_pick_ui(self, sim, sw, sh, to_big, rect, focus):
        """Click / drag on the big map picks a spot: a magnifier follows the cursor and a small menu offers Navigate (and Teleport in debug)."""
        mx, my, mw, mh = rect
        m = rl.get_mouse_position()
        inmap = mx <= m.x <= mx + mw and my <= m.y <= my + mh
        mr = self._menu_rect
        on_menu = mr is not None and mr[0] <= m.x <= mr[0] + mr[2] and mr[1] <= m.y <= mr[1] + mr[3]
        if rl.is_mouse_button_pressed(rl.MOUSE_BUTTON_RIGHT):
            self.sel, self._drag = None, False
        if rl.is_mouse_button_pressed(rl.MOUSE_BUTTON_LEFT) and inmap and not on_menu:
            self._drag = True
        if not rl.is_mouse_button_down(rl.MOUSE_BUTTON_LEFT):
            self._drag = False
        if self._drag and inmap:
            self.sel = ((m.x - mx) / mw * 2 * self.w.hx - self.w.hx, (m.y - my) / mh * 2 * self.w.hy - self.w.hy)
        if self.sel is None:
            self._menu_rect = None
            if self.wp:
                font.draw_text("Десен клик / избери точка: нова навигација", mx, my + mh + 6, 16, rl.Color(200, 220, 255, 255))
            return
        sx, sy = self.sel
        px, py = to_big(sx, sy)
        rl.draw_circle_lines(int(px), int(py), 8, rl.Color(255, 255, 255, 255))
        rl.draw_circle(int(px), int(py), 3, rl.Color(255, 60, 60, 255))
        # magnifier: ~240 m square of the overview, zoomed
        N, NH = self.ov.width, self.ov.height
        k = N / (2 * self.w.hx)
        half = 120 * k
        cx = min(max((sx + self.w.hx) * k, half), N - half)
        cy = min(max((sy + self.w.hy) * k, half), NH - half)
        S = 210
        bx = int(min(max(px + 18, 4), sw - S - 8))
        by = int(min(max(py - S - 30, 4), sh - S - 150))
        rl.draw_rectangle(bx - 3, by - 3, S + 6, S + 6, rl.Color(255, 255, 255, 255))
        rl.draw_texture_pro(self.ov, rl.Rectangle(cx - half, cy - half, half * 2, half * 2), rl.Rectangle(bx, by, S, S), rl.Vector2(0, 0), 0.0, rl.WHITE)
        qx = bx + S / 2 + ((sx + self.w.hx) * k - cx) / (half * 2) * S
        qy = by + S / 2 + ((sy + self.w.hy) * k - cy) / (half * 2) * S
        rl.draw_line(int(qx) - 10, int(qy), int(qx) + 10, int(qy), rl.Color(255, 40, 40, 255))
        rl.draw_line(int(qx), int(qy) - 10, int(qx), int(qy) + 10, rl.Color(255, 40, 40, 255))
        d = math.hypot(sx - focus[0], sy - focus[1])
        nm = self._street_at(sx, sy)
        lab = (nm + "  " if nm else "") + ("%d м" % d if d < 1000 else "%.1f км" % (d / 1000))
        rl.draw_rectangle(bx, by + S - 22, S, 22, rl.Color(10, 10, 14, 200))
        font.draw_text(font.fit(lab, 16, S - 8), bx + 4, by + S - 20, 16, rl.WHITE)
        btns = ["Навигирај тука"] + (["Телепортирај"] if self.debug else []) + (["Откажи навигација"] if self.wp else [])
        h, y0 = 34, by + S + 6
        self._menu_rect = (bx, y0, S, len(btns) * (h + 4))
        for i, b in enumerate(btns):
            if font.button(b, bx, y0 + i * (h + 4), S, h, 18) and not self._drag:
                if b.startswith("Навиг"):
                    self.wp, self.wp_t = (sx, sy), 0.0
                    self.set_banner("Навигација активирана  [G за GPS линија]", 3.0)
                    self.act = ("close",)
                elif b.startswith("Телеп"):
                    self.act = ("teleport", sx, sy)
                else:
                    self.wp = None
                    self.set_banner("Навигацијата е откажана", 2.0)
                self.sel = None

    def draw(self, sim, sw, sh, show_map, prompt, streaming, ppm, prompt_big=False, gps=None):
        W = self.w
        HX, HY = W.hx, W.hy
        st = sim.stats
        mpv = getattr(sim, "mp_view", None)
        c = sim.car
        on_dash = gps is not None and not show_map
        notice_x = int(sw * 0.77) if on_dash else sw // 2
        if getattr(sim, "breath", 1.0) < 1:
            x, y = sw // 2 - 100, int(sh * 0.72)
            hk.panel(x - 6, y - 26, 212, 44)
            font.draw_text("Воздух", x, y - 23, 18, rl.WHITE)
            rl.draw_rectangle(x, y, int(200 * sim.breath), 10, rl.SKYBLUE if sim.breath > 0.25 else rl.RED)
        if getattr(getattr(sim, "riding", None), "pid", None) is not None:
            font.draw_text(f"{c.name}   •   {sim.guns.get(sim.weapon, 0)}", 24, sh // 2, 18, rl.WHITE)
        top = self._top_right(sim, sw, mpv)
        wantedhud.draw_stars(sim, sw, top, sh)                           # wanted level: stars under the stats card (animates on change)
        if gps is None:
            self._vitals(sim, sw, sh)                                   # the cockpit has its own speed, health and fuel instruments
        if sim.mode != "car":
            wk = sim.walker
            if wk is not None:
                if wk.hurt_t > 0:
                    rl.draw_rectangle(0, 0, sw, sh, rl.Color(200, 20, 20, int(110 * min(1.0, wk.hurt_t / 0.35))))
                if wk.health <= 0 and wk.cause == "fight":
                    rl.draw_rectangle(0, 0, sw, sh, rl.Color(0, 0, 0, 170))
                    txt = TXT("hud.0017")
                    font.draw_text(txt, sw // 2 - font.measure_text(txt, 80) // 2, sh // 2 - 50, 80, rl.Color(255, 230, 90, 255))
                    frac = min(1.0, getattr(sim, "respawn_t", 0.0) / 10.0)   # actors.KO_RECOVER_S
                    cx, cy, ro = sw // 2, sh // 2 + 100, max(24, int(sh * 0.05))
                    rl.draw_ring(rl.Vector2(cx, cy), ro - 8, ro, -90.0, 270.0, 48, rl.Color(255, 255, 255, 50))
                    rl.draw_ring(rl.Vector2(cx, cy), ro - 8, ro, -90.0, -90.0 + 360.0 * frac, 48, rl.Color(255, 230, 90, 255))
                    sec = str(max(1, int(math.ceil(10.0 * (1.0 - frac)))))
                    font.draw_text(sec, cx - font.measure_text(sec, 28) // 2, cy - 14, 28, rl.Color(255, 240, 180, 255))
                elif wk.health <= 0:
                    fade = min(1.0, getattr(sim, "respawn_t", 0.0) / 0.6)
                    rl.draw_rectangle(0, 0, sw, sh, rl.Color(150, 12, 24, int(145 * fade)))
                    title = TXT("hud.0024")
                    reason = TXT(DEATH_REASONS.get(wk.cause, "hud.0031"))
                    title_size = int(min(64, sh * 0.1))
                    reason_size = int(min(30, sh * 0.05))
                    font.draw_text(title, sw // 2 - font.measure_text(title, title_size, True) // 2,
                                   sh // 2 - title_size, title_size, rl.Color(255, 234, 224, 255), True)
                    font.draw_text(reason, sw // 2 - font.measure_text(reason, reason_size, True) // 2,
                                   sh // 2 + 10, reason_size, rl.Color(255, 210, 170, 255), True)
                    hint = "[Enter] Продолжи"
                    font.draw_text(hint, sw // 2 - font.measure_text(hint, 22) // 2, sh // 2 + 64, 22, rl.Color(255, 240, 180, 235))
                k = sim.near_kiosk(wk.x, wk.y) if wk.health > 0 else None
                if k is not None:
                    self._menu(sim, sw, sh)
        if sim.mode == "car" and sim.car is not None and sim.car.kind in vehicles.FLY:
            self._heli_tips(sim, sw, sh)
        if sim.mode == "car" and sim.car is not None and sim.car.kind == vehicles.BTR and sim.riding is None:
            self._btr_tips(sim, sw, sh)
        if prompt:
            size = 30 if prompt_big else 22
            height = 62 if prompt_big else 42
            panel_y = sh - 86 - height
            wpx = font.measure_text(prompt, size)
            prompt_x = sw // 2 - wpx // 2
            if on_dash:
                prompt_x = min(sw - wpx - 22, max(22, notice_x - wpx // 2))
                panel_y = min(sh - height - 12, int(sh * 0.785))
            hk.panel(prompt_x - 18, panel_y, wpx + 36, height, 1.15, 0.5)
            p_col = rl.Color(130, 130, 130, 200) if getattr(self, "prompt_dim", False) else (hk.TEXT if hk.get_style()["light"] else rl.Color(255, 240, 150, 255))
            font.draw_text(prompt, prompt_x, panel_y + (height - size) // 2, size, p_col)
        cmp_ = getattr(sim, "compounds", None)
        bs_ = cmp_.bust_screen if cmp_ is not None else 0.0
        if bs_ > 0:                                                    # busted: stays until Enter is pressed
            a_ = 255
            rl.draw_rectangle(0, 0, sw, sh, rl.Color(7, 24, 66, int(a_ * 0.88)))
            info_ = cmp_.bust_info or {}
            scale_ = min(1.0, sh / 650)
            title_size_ = int(62 * scale_)
            body_size_ = int(20 * scale_)
            row_h_ = int(24 * scale_)
            box_w_ = min(sw - 32, int(900 * scale_))
            charges_ = info_.get("charges", [])
            rows_ = [charges_[i_:i_ + 2] for i_ in range(0, len(charges_), 2)]
            bail_lines_ = font.wrap(f"Пуштен си со кауција од {info_.get('bail', 0):,} денари до судење.", body_size_, box_w_ - 64)
            friend_ = info_.get("guarantor")
            friend_lines_ = font.wrap(f"Пријателот {friend_} гарантира за тебе, ова да ти е последен пат!" if friend_ else "", body_size_, box_w_ - 64) if friend_ else []
            content_h_ = title_size_ + 30 + 28 + len(rows_) * row_h_ + 20 + len(bail_lines_) * (body_size_ + 5) + len(friend_lines_) * (body_size_ + 5) + 32
            box_h_ = min(sh - 24, content_h_)
            bx_, by_ = (sw - box_w_) // 2, (sh - box_h_) // 2
            rl.draw_rectangle_rounded(rl.Rectangle(bx_, by_, box_w_, box_h_), 0.06, 12, rl.Color(13, 44, 104, int(a_ * 0.92)))
            rl.draw_rectangle(bx_ + 28, by_ + 16, box_w_ - 56, 3, rl.Color(94, 165, 255, int(a_ * 0.9)))
            y_ = by_ + 30
            title_ = "УАПСЕН!"
            font.draw_text(title_, sw // 2 - font.measure_text(title_, title_size_) // 2, y_, title_size_, rl.Color(255, 222, 130, a_))
            y_ += title_size_ + 12
            heading_ = "КРИВИЧНА ПРИЈАВА"
            font.draw_text(heading_, sw // 2 - font.measure_text(heading_, body_size_ + 2, True) // 2, y_, body_size_ + 2, rl.Color(177, 210, 255, a_), True)
            y_ += 30
            if not rows_:
                rows_ = [[("Нема пријавени кривични дела", 0)]]
            col_w_ = (box_w_ - 64) // 2
            for row_ in rows_:
                for col_, (label_, count_) in enumerate(row_):
                    charge_ = f"• {label_}" + (f" ×{count_}" if count_ > 1 else "")
                    font.draw_text(font.fit(charge_, body_size_, col_w_ - 8), bx_ + 32 + col_ * col_w_, y_, body_size_, rl.Color(238, 244, 255, a_))
                y_ += row_h_
            y_ += 8
            for line_ in bail_lines_:
                font.draw_text(line_, sw // 2 - font.measure_text(line_, body_size_) // 2, y_, body_size_, rl.Color(255, 255, 255, a_))
                y_ += body_size_ + 5
            for line_ in friend_lines_:
                font.draw_text(line_, sw // 2 - font.measure_text(line_, body_size_) // 2, y_, body_size_, rl.Color(170, 214, 255, a_))
                y_ += body_size_ + 5
        t, s = self.banner
        if s > 0:
            a = min(1.0, s / 0.5)
            bs = max(12, min(22, int(sh * 0.025))) if on_dash else max(16, min(30, round(sh * 0.03)))
            limit = int(sw * 0.44) - 56 if on_dash else int(sw * 0.50) - 56
            wpx = font.measure_text(t, bs, True)
            if wpx > limit:                                       # long (radio track) titles: shrink, then cut
                bs = max(11 if on_dash else 15, int(bs * limit / wpx))
                t = font.fit(t, bs, limit, True)
                wpx = font.measure_text(t, bs, True)
            by = sh - bs - 17 if on_dash else max(46, int(sh * 0.075))
            bx = notice_x - wpx // 2
            hk.panel(bx - 28, by - 10, wpx + 56, bs + 22, a, 0.5)
            ac = hk.GOLD
            rl.draw_rectangle_rounded(rl.Rectangle(bx - 18, by + 4, 4, bs - 6), 1.0, 4, rl.Color(ac.r, ac.g, ac.b, int(255 * a)))
            bt_col = hk.TEXT if hk.get_style()["light"] else rl.Color(255, 236, 150, 255)
            font.draw_text(t, bx, by, bs, rl.Color(bt_col.r, bt_col.g, bt_col.b, int(255 * a)), True)
        pn, pl, ps = self.place
        if ps > 0:
            a = max(0.0, min(1.0, ps / 0.6, (self.place_t0 - ps) / 0.4 + 0.01))    # (was 5.0 - ps: invisible while more than 5 s were left)
            title_size, desc_size = (18, 12) if on_dash else (32, 18)
            if on_dash:
                pn = font.fit(pn, title_size, int(sw * 0.44) - 48, True)
                pl = font.fit(pl, desc_size, int(sw * 0.44) - 48)
            wn, wl = font.measure_text(pn, title_size, True), font.measure_text(pl, desc_size)
            bw = max(wn, wl) + 48
            bx, by = notice_x - bw // 2, int(sh * (0.852 if on_dash else 0.07))
            div_y = title_size + (7 if on_dash else 12)
            hk.panel(bx, by, bw, 46 if on_dash else 78, a, 0.2)
            ac = hk.GOLD
            rl.draw_rectangle(bx + 24, by + div_y, bw - 48, 1, rl.Color(ac.r, ac.g, ac.b, int(130 * a)))
            pt_col = ac if hk.get_style()["light"] else rl.Color(255, 226, 120, 255)
            pl_col = hk.DIM if hk.get_style()["light"] else rl.Color(222, 232, 255, 255)
            font.draw_text(pn, notice_x - wn // 2, by + 6, title_size, rl.Color(pt_col.r, pt_col.g, pt_col.b, int(255 * a)), True)
            font.draw_text(pl, notice_x - wl // 2, by + div_y + 6, desc_size, rl.Color(pl_col.r, pl_col.g, pl_col.b, int(235 * a)))
        if streaming:
            n, tot = streaming
            if tot > 0 and n < tot:
                bw = 220
                hk.thin_bar(sw // 2 - bw // 2, sh - 24, bw, 6, n / tot, rl.Color(120, 190, 250, 255))
                font.draw_text((TXT("hud.0018") + f'{n}/{tot}'), sw // 2 - bw // 2, sh - 44, 14, rl.Color(200, 200, 200, 220))
        self._street_label(sim.focus()[0], sim.focus()[1], sw, sh)
        # ---- minimap / map
        fx, fy, _a, _b = sim.focus()
        ang = sim.car.h if sim.mode == "car" else sim.walker.h
        N, NH = self.ov.width, self.ov.height
        k = N / (2 * HX)
        if not show_map:
            self.sel, self._drag, self._menu_rect = None, False, None
            st_hud = hk.get_style()
            mode_hud = st_hud["mode"]
            m_pos = st_hud["map_pos"]
            m_shape = st_hud["map_shape"]
            if mode_hud == "retro":
                ms = max(106, min(142, int(sh * 0.16)))
                mx, my = sw - ms - 24, sh - ms - 22
            else:
                ms = max(130, min(280, int(sh * 0.25)))
                if m_pos == "tl":
                    mx, my = 16, 16
                elif m_pos == "bl":
                    mx, my = 16, sh - ms - (42 if mode_hud == "classic_gta" else 16)
                else:
                    mx, my = sw - ms - 16, sh - ms - 16
            if mpv and mpv.get("network"):
                ny_net = my + ms + 10 if m_pos == "tl" else my - 71
                _draw_network(mpv["network"], mx, ny_net, max(148, min(190, ms)))
            mh = ms
            if gps is not None:
                mx, my, ms, mh = int(gps.x), int(gps.y), max(1, int(gps.width)), max(1, int(gps.height))
                mode_hud, m_shape = "gps", "square"
            span = 380
            half = span * k / 2
            half_y = half * mh / ms
            cx = min(max((fx + HX) * k, half), N - half)
            cy = min(max((fy + HY) * k, half_y), NH - half_y)
            mr, mcx, mcy = min(ms, mh) / 2, mx + ms / 2, my + mh / 2
            is_circ = (m_shape == "circle")

            # Click on the minimap opens the full map (same as pressing M)
            if not rl.is_cursor_hidden():
                mp_ = rl.get_mouse_position()
                mm_hover = (((mp_.x - mcx) ** 2 + (mp_.y - mcy) ** 2 <= (mr + 4) ** 2)
                            if is_circ else (mx <= mp_.x <= mx + ms and my <= mp_.y <= my + mh))
                if mm_hover and rl.is_mouse_button_pressed(rl.MOUSE_BUTTON_LEFT):
                    self.act = ("toggle_map",)
            else:
                mm_hover = False

            if is_circ:
                rl.draw_circle(int(mcx), int(mcy + 3), mr + 5, rl.Color(0, 0, 0, 90))
                rl.draw_circle(int(mcx), int(mcy), mr + 3, rl.Color(14, 16, 22, 255))
                RL.rlSetTexture(self.ov.id)
                RL.rlBegin(RL.RL_TRIANGLES)
                RL.rlColor4ub(255, 255, 255, 255)
                tc, v2 = RL.rlTexCoord2f, RL.rlVertex2f
                u_c, v_c = cx / N, cy / NH
                u_h, v_h = half / N, half / NH
                ring = _MM_RING
                for i in range(24):
                    ux0, uy0 = ring[i]
                    ux1, uy1 = ring[i + 1]
                    tc(u_c, v_c); v2(mcx, mcy)
                    # Screen Y points down. Emit front-facing triangles even after rain restores culling.
                    tc(u_c + ux1 * u_h, v_c + uy1 * v_h); v2(mcx + ux1 * mr, mcy + uy1 * mr)
                    tc(u_c + ux0 * u_h, v_c + uy0 * v_h); v2(mcx + ux0 * mr, mcy + uy0 * mr)
                RL.rlEnd()
                RL.rlSetTexture(0)
                hk.minimap_frame(mcx, mcy, mr)
                if mm_hover:
                    rl.draw_ring(rl.Vector2(mcx, mcy), max(0.0, mr - 1.5), mr + 1.5, 0, 360, 36, rl.Color(255, 255, 255, 95))
            else:
                v2 = RL.rlVertex2f
                if gps is None:
                    rl.draw_rectangle(int(mx - 2), int(my - 2), int(ms + 4), int(ms + 4), rl.Color(12, 14, 20, 230))
                rl.draw_texture_pro(self.ov,
                                    rl.Rectangle(cx - half, cy - half_y, half * 2.0, half_y * 2.0),
                                    rl.Rectangle(float(mx), float(my), float(ms), float(mh)),
                                    rl.Vector2(0, 0), 0.0, rl.WHITE if gps is None else rl.Color(202, 231, 210, 255))
                if mode_hud == "retro":
                    rl.draw_rectangle(int(mx), int(my), int(ms), int(ms), rl.Color(30, 60, 24, 58))
                elif mode_hud == "tactical":
                    rl.draw_rectangle(int(mx), int(my), int(ms), int(ms), rl.Color(12, 40, 20, 62))
                elif mode_hud == "cyber":
                    rl.draw_rectangle(int(mx), int(my), int(ms), int(ms), rl.Color(8, 22, 48, 52))
                if gps is None:
                    hk.minimap_box_frame(mx, my, ms, m_shape)
                if mm_hover:
                    rl.draw_rectangle_lines(int(mx), int(my), int(ms), int(mh), rl.Color(255, 255, 255, 115))
                if mode_hud == "phone":
                    hk.panel(mx, my - 26, ms, 24, 0.96, 0.45)
                    font.draw_text("GPS · Скопје", int(mx + 10), int(my - 21), 13, st_hud["accent"], True)

            mr_in2 = (mr - 2.0) ** 2
            scale_mm = ms / (half * 2.0)
            off_x = mx - (cx - half) * scale_mm + HX * k * scale_mm
            off_y = my - (cy - half_y) * scale_mm + HY * k * scale_mm
            ks = k * scale_mm

            def inside(qx, qy):
                if is_circ:
                    return (qx - mcx) ** 2 + (qy - mcy) ** 2 < mr_in2
                return mx + 3 < qx < mx + ms - 3 and my + 3 < qy < my + mh - 3

            def to_mm(x, y):
                return off_x + x * ks, off_y + y * ks

            wr = span * 0.5 + 2.0
            wcx, wcy, wr2 = cx / k - HX, cy / k - HY, wr * wr   # the minimap's world circle: cheap pre-cull

            def near(x, y):
                return abs(x - wcx) < wr and abs(y - wcy) < wr and (x - wcx) ** 2 + (y - wcy) ** 2 < wr2

            if gps is not None:
                rl.begin_scissor_mode(mx, my, ms, mh)
            if getattr(sim, "kit", None):
                for x_, y_, key_ in sim.kit.sites:
                    if (x_-wcx)**2 + (y_-wcy)**2 < wr2:
                        qx, qy = to_mm(x_, y_)
                        if inside(qx, qy):
                            rl.draw_circle_v(rl.Vector2(qx,qy), 4, rl.Color(44,238,205,255))
            for pk in sim.pickups:
                if pk[3] and abs(pk[0] - wcx) < wr and abs(pk[1] - wcy) < wr and (pk[0] - wcx) ** 2 + (pk[1] - wcy) ** 2 < wr2:
                    qx, qy = to_mm(pk[0], pk[1])
                    if inside(qx, qy):
                        if pk[2] in WEAPONS:                              # soft halo so weapons stand out
                            rl.draw_circle_v(rl.Vector2(qx, qy), 7.0, rl.Color(255, 200, 60, 90))
                        rl.draw_circle_v(rl.Vector2(qx, qy), 2.5, rl.Color(255, 200, 40, 255) if pk[2] == "burek" else rl.Color(230, 40, 40, 255))
                        if pk[2] in WEAPONS:                              # weapons carry their first letter
                            font.draw_text(WEAPONS[pk[2]][0][:1], int(qx) + 4, int(qy) - 8, 12, rl.Color(150, 10, 10, 255))
            sc = getattr(self, "_site_cache", None)
            if sc is None or (wcx - sc[0]) ** 2 + (wcy - sc[1]) ** 2 > 10000.0:
                sc = self._site_cache = (wcx, wcy, [s for s in self.sites if (s[1] - wcx) ** 2 + (s[2] - wcy) ** 2 < (span * 0.5 + maplegend._reach(s) + 120.0) ** 2])
            maplegend.draw(sc[2], to_mm, False, lambda q: inside(q[0], q[1]),
                           ajvar_open=getattr(getattr(sim, "ajvar", None), "open", False),
                           near=lambda x, y, r: abs(x - wcx) < wr + r and abs(y - wcy) < wr + r and (x - wcx) ** 2 + (y - wcy) ** 2 < (wr + r) ** 2)
            for name, x, y, _yaw in getattr(sim.w, "stations", ()) or ():     # railway stations, named
                qx, qy = off_x + x * ks, off_y + y * ks
                if inside(qx, qy):
                    rl.draw_rectangle_v(rl.Vector2(qx - 3, qy - 3), rl.Vector2(6, 6), rl.Color(150, 40, 40, 255))
                    if name:
                        font.draw_text(name, int(qx) + 5, int(qy) - 7, 12, rl.Color(150, 40, 40, 255))
            # Batch all trains, parked bodies, buses, and traffic cars into ONE single RL_QUADS draw
            RL.rlSetTexture(0)
            RL.rlBegin(RL.RL_QUADS)
            c4 = RL.rlColor4ub
            c4(30, 30, 30, 255)
            for t_ in getattr(getattr(sim, "trains", None), "trains", ()):    # trains
                tx_, ty_, _z, _h = t_.line.at(t_.s)
                qx, qy = off_x + tx_ * ks, off_y + ty_ * ks
                if inside(qx, qy):
                    v2(qx - 2, qy - 2); v2(qx - 2, qy + 2); v2(qx + 2, qy + 2); v2(qx + 2, qy - 2)
            c4(170, 175, 185, 230)
            for bd in sim.bodies:                                            # parked and standing vehicles
                if bd is not c and bd.alive and abs(bd.x - wcx) < wr and abs(bd.y - wcy) < wr and (bd.x - wcx) ** 2 + (bd.y - wcy) ** 2 < wr2:
                    qx, qy = off_x + bd.x * ks, off_y + bd.y * ks
                    if inside(qx, qy):
                        v2(qx - 1, qy - 1); v2(qx - 1, qy + 2); v2(qx + 2, qy + 2); v2(qx + 2, qy - 1)
            c4(250, 190, 40, 255)
            for bus in sim.transit.buses:
                bb_ = bus.body
                if bb_ is not None:
                    qx, qy = off_x + bb_.x * ks, off_y + bb_.y * ks
                    if inside(qx, qy):
                        v2(qx - 2, qy - 2); v2(qx - 2, qy + 3); v2(qx + 3, qy + 3); v2(qx + 3, qy - 2)
            c4(250, 250, 250, 230)
            for cc in sim.traffic.cars:
                if abs(cc.x - wcx) < wr and abs(cc.y - wcy) < wr and (cc.x - wcx) ** 2 + (cc.y - wcy) ** 2 < wr2:
                    qx, qy = off_x + cc.x * ks, off_y + cc.y * ks
                    if inside(qx, qy):
                        v2(qx - 1, qy - 1); v2(qx - 1, qy + 2); v2(qx + 2, qy + 2); v2(qx + 2, qy - 1)
            RL.rlEnd()
            for j in sim.services.jobs:
                if j.body is not None:
                    qx, qy = to_mm(j.body.x, j.body.y)
                    if inside(qx, qy):
                        rl.draw_circle_v(rl.Vector2(qx, qy), 4, rl.Color(60, 120, 255, 255) if int(rl.get_time() * 4) & 1 else rl.Color(255, 50, 50, 255))
            wantedhud.draw_blips(sim, to_mm, inside, mcx, mcy, mr)                      # wanted level: police, helicopters, roadblocks
            for q in (getattr(sim, "mp_view", None) or {}).get("players", ()):          # the other players, in their colours
                qx, qy = to_mm(q["x"], q["y"])
                if not inside(qx, qy):                                                  # off the minimap: pinned to its rim
                    d = math.hypot(qx - mcx, qy - mcy) or 1.0
                    qx, qy = mcx + (qx - mcx) / d * (mr - 6), mcy + (qy - mcy) / d * (mr - 6)
                pulse = (time.monotonic() % 1.2) / 1.2
                center = rl.Vector2(qx, qy)
                rl.draw_ring(center, 6 + 7 * pulse, 8 + 7 * pulse, 0, 360, 32, rl.Color(*q["color"], int(210 * (1 - pulse))))
                rl.draw_circle_v(center, 6, rl.WHITE)
                rl.draw_circle_v(center, 4.5, rl.Color(*q["color"], 255))
            if self.wp:                                                                 # waypoint, pinned to the rim when off the minimap
                qx, qy = to_mm(*self.wp)
                if not inside(qx, qy):
                    d = math.hypot(qx - mcx, qy - mcy) or 1.0
                    qx, qy = mcx + (qx - mcx) / d * (mr - 6), mcy + (qy - mcy) / d * (mr - 6)
                rl.draw_circle_v(rl.Vector2(qx, qy), 6, rl.WHITE)
                rl.draw_circle_v(rl.Vector2(qx, qy), 4.5, rl.Color(40, 160, 255, 255))
            if (missions := getattr(sim, "missions", None)) is not None and missions.enabled:
                from missions.view import map_pins
                map_pins(missions, to_mm, inside, 5)
            qx, qy = to_mm(fx, fy)
            self._arrow(qx, qy, ang, 15 if gps is None else min(10, mh * 0.20))
            if gps is not None:
                rl.end_scissor_mode()
            if is_circ:
                hk.panel(mcx - 11, my - 9, 22, 22, 1.4, 0.5)
                font.draw_text("С", int(mcx - font.measure_text("С", 14, True) / 2), my - 6, 14, hk.GOLD, True)
            if mode_hud == "classic_gta":
                # Integrated health & fuel bars directly underneath the bottom-left square minimap!
                hp_g = (max(0.0, sim.car.health) / 100.0) if (sim.mode == "car" and sim.car is not None) else (max(0.0, sim.walker.health) / 100.0 if sim.walker is not None else 1.0)
                fu_g = max(0.0, getattr(sim.car, "fuel", 1.0)) if (sim.mode == "car" and sim.car is not None) else 1.0
                by_g = my + ms + 8
                rl.draw_rectangle(int(mx - 2), int(by_g - 2), int(ms + 4), 22, rl.Color(10, 12, 16, 220))
                hw_g = ms // 2 - 4 if sim.mode == "car" else ms - 4
                hk.thin_bar(mx + 2, by_g + 3, hw_g, 12, hp_g, hk.health_col(hp_g))
                if sim.mode == "car":
                    hk.thin_bar(mx + ms // 2 + 2, by_g + 3, ms // 2 - 4, 12, fu_g, hk.RED if fu_g < 0.15 else st_hud["accent2"])
        else:
            mx, my, mw, mh = self.map_rect(sw, sh)
            rl.draw_rectangle(0, 0, sw, sh, rl.Color(6, 6, 10, 175))           # dim the game behind the map: the map is the focus
            rl.draw_rectangle(mx - 4, my - 4, mw + 8, mh + 8, rl.Color(20, 20, 24, 255))
            rl.draw_texture_pro(self.ov, rl.Rectangle(0, 0, N, NH), rl.Rectangle(mx, my, mw, mh), rl.Vector2(0, 0), 0.0, rl.WHITE)
            to_big = lambda x, y: (mx + (x + HX) / (2 * HX) * mw, my + (y + HY) / (2 * HY) * mh)
            if getattr(sim, "kit", None):
                for x_, y_, key_ in sim.kit.sites:
                    qx, qy = to_big(x_, y_)
                    rl.draw_circle(int(qx), int(qy), 5, rl.Color(20,217,186,255))
                    font.draw_text(fieldgear.NAMES[key_][:2], int(qx)+6, int(qy)-9, 15, rl.Color(8,80,74,255), True)
            for pk in sim.pickups:
                if pk[3] and pk[2] == "burek":
                    qx, qy = to_big(pk[0], pk[1])
                    rl.draw_circle(int(qx), int(qy), 3, rl.Color(255, 200, 40, 255))
                elif pk[3] and pk[2] in WEAPONS:                 # weapons: red dot + first letter (П, У, К, З ...)
                    qx, qy = to_big(pk[0], pk[1])
                    rl.draw_circle(int(qx), int(qy), 10, rl.Color(255, 200, 60, 90))      # soft halo
                    rl.draw_circle(int(qx), int(qy), 4, rl.Color(220, 30, 30, 255))
                    font.draw_text(WEAPONS[pk[2]][0][:1], int(qx) + 5, int(qy) - 9, 15, rl.Color(150, 10, 10, 255))
            for b in sim.bodies:                                           # medical helicopters
                if b.kind in vehicles.FLY and b.alive:
                    hq = to_big(b.x, b.y)
                    self._heli_mark(hq[0], hq[1], 7, 15)
            for name, lat, lon, _n in slang.LANDMARKS:
                x, y = project(lat, lon)
                if abs(x) < HX and abs(y) < HY:
                    qx, qy = to_big(x, y)
                    font.draw_text(name, int(qx) + 6, int(qy) - 8, 16, rl.Color(20, 30, 90, 255))
                    rl.draw_circle(int(qx), int(qy), 4, rl.Color(20, 30, 90, 255))
            for name, x, y, _yaw in getattr(sim.w, "stations", ()) or ():     # railway stations
                qx, qy = to_big(x, y)
                rl.draw_rectangle(int(qx) - 4, int(qy) - 4, 8, 8, rl.Color(150, 40, 40, 255))
                if name:
                    font.draw_text(name, int(qx) + 7, int(qy) - 8, 15, rl.Color(150, 40, 40, 255))
            for t_ in getattr(getattr(sim, "trains", None), "trains", ()):    # trains
                tx_, ty_, _z, _h = t_.line.at(t_.s)
                qx, qy = to_big(tx_, ty_)
                rl.draw_rectangle(int(qx) - 3, int(qy) - 3, 6, 6, rl.Color(30, 30, 30, 255))
            maplegend.draw(self.sites, to_big, True, ajvar_open=getattr(getattr(sim, "ajvar", None), "open", False))
            maplegend.draw_legend(font, sw, sh, mx + 12, my + mh - 12 - (12 + 24 * len(maplegend.KINDS)))
            for name, x, y in self.markers:
                qx, qy = to_big(x, y)
                rl.draw_circle(int(qx), int(qy), 4, rl.Color(120, 30, 30, 255))
                font.draw_text(name, int(qx) + 7, int(qy) - 8, 16, rl.Color(120, 30, 30, 255))
            for q in (getattr(sim, "mp_view", None) or {}).get("players", ()):
                qx, qy = to_big(q["x"], q["y"])
                rl.draw_circle(int(qx), int(qy), 9, rl.WHITE)
                rl.draw_circle(int(qx), int(qy), 7, rl.Color(*q["color"], 255))
                font.draw_text(q["name"], int(qx) + 11, int(qy) - 9, 18, rl.Color(*q["color"], 255))
            if (missions := getattr(sim, "missions", None)) is not None and missions.enabled:
                from missions.view import map_pins
                map_pins(missions, to_big, lambda x, y: mx <= x <= mx + mw and my <= y <= my + mh, 7)
            qx, qy = to_big(fx, fy)
            self._arrow(qx, qy, ang, 20)
            font.draw_text(TXT("hud.0019"), mx, my - 30, 22, rl.Color(255, 255, 255, 255))
            if self.wp:
                qx, qy = to_big(*self.wp)
                rl.draw_circle(int(qx), int(qy), 9, rl.WHITE)
                rl.draw_circle(int(qx), int(qy), 6, rl.Color(40, 160, 255, 255))
            self._map_pick_ui(sim, sw, sh, to_big, (mx, my, mw, mh), (fx, fy))

    def _top_right(self, sim, sw, mpv):
        """Layout-aware money/clock/tally HUD block; returns the y bottom on the right edge for wanted stars."""
        st = sim.stats
        clk = sim.clock
        st_hud = hk.get_style()
        mode = st_hud["mode"]
        wallet = f"{sim.money:,}".replace(",", " ") + TXT("hud.0004")
        lab = clk.label()
        pz = getattr(sim, "money_pulse", 0.0)
        rows = ((TXT("hud.0005"), st["burek"]), (TXT("hud.0006"), st["peds"]), (TXT("hud.0007"), st.get("ko", 0)),
                (TXT("hud.0008"), st["stolen"]), (TXT("hud.0009"), st["boom"]), (TXT("hud.0010"), st["deaths"]))

        if mode == "sports":
            # Slim horizontal telemetry bar across top-center
            bw = min(sw - 340, 520)
            bx = (sw - bw) // 2
            hk.panel(bx, 10, bw, 44, 0.94, 0.2)
            hk.num(wallet, bx + 16, 15, 28, hk.GREEN)
            hk.num(lab, bx + bw - 16 - hk.num_w(lab, 26), 16, 26, hk.TEXT)
            mid_s = f"Бурек {st['burek']}  ·  Коли {st['stolen']}  ·  КО {st.get('ko', 0)}"
            mw = font.measure_text(mid_s, 15, True)
            font.draw_text(mid_s, bx + (bw - mw) // 2, 23, 15, hk.DIM, True)
            return 52

        if mode == "phone":
            # Dynamic Island status pill top-left + compact tally pill top-right
            pw_i = 320
            hk.panel(16, 12, pw_i, 44, 0.96, 0.5)
            hk.num(lab, 32, 18, 24, hk.TEXT)
            hk.num(wallet, 112, 17, 26, st_hud["accent2"])
            hk.thin_bar(32, 48, pw_i - 32, 3, max(0.02, sim.money / WEALTH_GOAL), st_hud["accent"])
            return 52

        if mode == "retro":
            # Minimal clock top-right (wallet & speed live in the full-width bottom Yugo dashboard!)
            hk.panel(sw - 126, 54, 110, 42, 0.94)
            hk.num(lab, sw - 114, 60, 28, st_hud["accent"])
            return 100

        if mode == "minimal":
            # Frameless floating crisp typography top-right
            R = sw - 18
            hk.num(lab, R - hk.num_w(lab, 32), 14, 32, hk.TEXT)
            hk.num(wallet, R - hk.num_w(wallet, 34), 48, 34, st_hud["accent2"])
            mini_s = f"Б:{st['burek']}  К:{st['stolen']}  П:{st['peds']}"
            font.draw_text(mini_s, R - font.measure_text(mini_s, 14, True), 86, 14, hk.DIM, True)
            return 106

        if mode == "classic_gta":
            # Classic 2000s open-world giant outlined clock + huge green cash stack top-right
            R = sw - 20
            self._big(lab, R - font.measure_text(lab, 34, True), 14, 34, rl.Color(235, 238, 244, 255))
            self._big(wallet, R - font.measure_text(wallet, 40, True), 52, 40, st_hud["accent"])
            return 104

        if mode == "tactical":
            # Live rotating compass tape top-center + phosphor-green telemetry top-right
            ang_h = sim.car.h if (sim.mode == "car" and sim.car is not None) else (sim.walker.h if sim.walker is not None else 0.0)
            hk.compass_tape(sw // 2, 10, min(360, max(200, sw // 4)), 30, ang_h)
            R, w = sw - 16, 224
            x = R - w
            hk.panel(x, 12, w, 72, 0.9)
            hk.num(wallet, x + 12, 18, 28, st_hud["accent"])
            hk.num(lab, R - 12 - hk.num_w(lab, 24), 20, 24, hk.TEXT)
            font.draw_text(f"БУРЕК {st['burek']}  ·  КОЛИ {st['stolen']}", x + 12, 54, 14, hk.DIM, True)
            return 88

        # Default card layout (glass, comic, cyber, arcade) — shaped by hk.panel!
        R, w = sw - 16, 252
        x = R - w
        hk.panel(x, 12, w, 84)
        size = 36 + int(pz * 6)
        while size > 16 and hk.num_w(wallet, size) > w - 112:
            size -= 2
        hk.coin(x + 24, 38, 11 + pz * 2)
        wc = hk.GREEN if st_hud["light"] else rl.Color(130 + int(pz * 120), 232, 142 - int(pz * 80), 255)
        hk.num(wallet, x + 44, 20 - int(pz * 3), size, wc)
        hk.num(lab, R - 14 - hk.num_w(lab, 30), 17, 30, hk.TEXT)
        tag = TXT("hud.0002") if clk.rush else (TXT("hud.0003") if clk.dark > 0.5 else "")
        if tag:
            font.draw_text(tag, R - 14 - font.measure_text(tag, 13, True), 48, 13, rl.Color(255, 130, 100, 255) if clk.rush else hk.BLUE, True)
        if mpv:
            font.draw_text("Тим: %d" % mpv["team"], x + 16, 66, 18, rl.Color(120, 200, 255, 255), True)
        else:
            goal = TXT("hud.0022") if sim.money < WEALTH_GOAL else TXT("hud.0023")
            font.draw_text(font.fit(goal, 13, w - 32), x + 16, 64, 13, hk.DIM)
            hk.thin_bar(x + 16, 82, w - 32, 4, max(0.02, sim.money / WEALTH_GOAL), hk.GOLD)
        y0 = 12 + 84 + 8
        h = 14 + 21 * len(rows)
        hk.panel(x, y0, w, h, 0.8)
        for i, (lbl, val) in enumerate(rows):
            yy = y0 + 8 + i * 21
            font.draw_text(font.fit(lbl, 15, w - 80), x + 16, yy, 15, hk.GOLD if i == 0 else hk.DIM)
            v = str(val)
            font.draw_text(v, R - 16 - font.measure_text(v, 16, True), yy - 1, 16, hk.GOLD if i == 0 else hk.TEXT, True)
        return y0 + h

    def _vitals(self, sim, sw, sh):
        """Layout-aware vitals & speedometer / weapon cluster (10 genuinely distinct layouts)."""
        tool = getattr(getattr(sim, "kit", None), "key", None)
        unarmed = fieldgear.NAMES[tool] if tool else TXT("hud.0015")
        st_hud = hk.get_style()
        mode = st_hud["mode"]
        in_car = (sim.mode == "car" and sim.car is not None)
        c = sim.car if in_car else None
        wk = sim.walker if not in_car else None
        hp = (max(0.0, c.health) / 100.0) if in_car else (max(0.0, wk.health) / 100.0 if wk is not None else 1.0)
        fu = max(0.0, getattr(c, "fuel", 1.0)) if in_car else 1.0
        kmh_val = (c.speed * 3.6) if in_car else 0.0
        kmh = str(int(kmh_val))

        if mode == "sports":
            # Analog 240° radial needle speedometer in bottom-right!
            if in_car:
                r = min(84, max(62, int(sh * 0.095)))
                hk.radial_speedo(sw - r - 24, sh - r - 38, r, kmh_val, 180.0, hp, fu, c.name)
                return
            x, w, h = sw - 260 - 16, 260, 106
            y = sh - 16 - h
            hk.panel(x, y, w, h)
            if wk is not None:
                import actors as _a
                armed = wk.weapon in _a.WEAPONS and wk.ammo > 0
                self.weapon_icon(wk.weapon if armed else (tool or "fist"), x + 12, y + 18, 32)
                gun = _a.WEAPONS[wk.weapon][0] if armed else unarmed
                font.draw_text(font.fit(gun, 16, w - 120), x + 104, y + 20, 16, hk.TEXT, True)
                hk.seg_bar(x + 14, y + 76, w - 28, 12, hp, hk.health_col(hp), 16)
            return

        if mode == "cyber":
            # Bottom-center wide chamfered cockpit wing bar!
            cw = min(sw - 60, 460)
            ch = 78
            cx, cy = (sw - cw) // 2, sh - ch - 16
            hk.chamfer_panel(cx, cy, cw, ch, 14)
            wing = cw // 3 - 20
            font.draw_text("ЗДРАВЈЕ", cx + 18, cy + 16, 12, hk.DIM, True)
            hk.seg_bar(cx + 18, cy + 34, wing, 14, hp, hk.health_col(hp), 10)
            if in_car:
                hk.num(kmh, cx + cw // 2 - hk.num_w(kmh, 52) // 2, cy + 6, 52, st_hud["accent"])
                font.draw_text(TXT("hud.0011"), cx + cw // 2 - font.measure_text(TXT("hud.0011"), 12, True) // 2, cy + 58, 12, hk.DIM, True)
                font.draw_text("ГОРИВО", cx + cw - wing - 18, cy + 16, 12, hk.DIM, True)
                hk.seg_bar(cx + cw - wing - 18, cy + 34, wing, 14, fu, hk.RED if fu < 0.15 else st_hud["accent2"], 10)
            elif wk is not None:
                import actors as _a
                armed = wk.weapon in _a.WEAPONS and wk.ammo > 0
                gun = _a.WEAPONS[wk.weapon][0] if armed else unarmed
                font.draw_text(font.fit(gun, 17, cw // 3 + 20), cx + cw // 2 - 48, cy + 20, 17, st_hud["accent2"], True)
                if armed and wk.weapon not in _a.MELEE:
                    hk.num(str(wk.ammo), cx + cw - 72, cy + 24, 28, st_hud["accent"])
            return

        if mode == "retro":
            # Full-width 1980s Yugo dashboard binnacle along the bottom!
            dh = max(124, min(160, int(sh * 0.18)))
            dy = sh - dh - 12
            dw = sw - 28
            hk.panel(14, dy, dw, dh, 0.96)
            # Left: twin amber LED clusters for Health & Fuel
            lw = min(280, max(180, dw // 4))
            font.draw_text("ЗДРАВЈЕ", 28, dy + 22, 15, hk.DIM, True)
            hk.seg_bar(28, dy + 42, lw, 16, hp, st_hud["accent2"] if hp > 0.25 else hk.RED, 14)
            font.draw_text("ГОРИВО" if in_car else "ОРУЖЈЕ", 28, dy + 72, 15, hk.DIM, True)
            if in_car:
                hk.seg_bar(28, dy + 92, lw, 16, fu, hk.RED if fu < 0.15 else st_hud["accent"], 14)
            elif wk is not None:
                import actors as _a
                armed = wk.weapon in _a.WEAPONS and wk.ammo > 0
                font.draw_text(_a.WEAPONS[wk.weapon][0] if armed else unarmed, 28, dy + 92, 18, hk.TEXT, True)
            # Center: huge glowing amber speedometer + odometer wallet
            cx_m = sw // 2 - 40
            if in_car:
                hk.num(kmh, cx_m - hk.num_w(kmh, 66) // 2, dy + 8, 66, st_hud["accent"])
                font.draw_text(TXT("hud.0011") + "  ·  " + font.fit(c.name, 16, 180), cx_m - 76, dy + 74, 16, hk.TEXT, True)
            else:
                hk.num(f"{int(hp * 100)}%", cx_m - 42, dy + 14, 54, st_hud["accent2"])
            wal = f"{sim.money:,}".replace(",", " ") + TXT("hud.0004")
            rl.draw_rectangle(cx_m - 90, dy + dh - 34, 180, 24, rl.Color(12, 10, 8, 240))
            rl.draw_rectangle_lines(cx_m - 90, dy + dh - 34, 180, 24, st_hud["border"])
            font.draw_text(wal, cx_m - font.measure_text(wal, 16, True) // 2, dy + dh - 30, 16, st_hud["accent2"], True)
            return

        if mode == "tactical":
            # Left-edge vertical telemetry columns + phosphor numeric readout!
            by = sh - 16 - 118
            hk.v_bar(18, by, 14, 114, hp, st_hud["accent"] if hp > 0.25 else hk.RED)
            hk.v_bar(38, by, 14, 114, fu, st_hud["accent2"] if fu >= 0.15 else hk.RED)
            if in_car:
                hk.num(kmh, 64, by + 18, 66, st_hud["text"])
                font.draw_text(TXT("hud.0011"), 66, by + 84, 15, st_hud["accent"], True)
                font.draw_text(font.fit(c.name, 14, 190), 66, by + 102, 14, hk.DIM)
            elif wk is not None:
                import actors as _a
                armed = wk.weapon in _a.WEAPONS and wk.ammo > 0
                self.weapon_icon(wk.weapon if armed else (tool or "fist"), 64, by + 26, 32)
                gun = _a.WEAPONS[wk.weapon][0] if armed else unarmed
                font.draw_text(font.fit(gun, 16, 160), 64, by + 68, 16, st_hud["text"], True)
                if armed and wk.weapon not in _a.MELEE:
                    hk.num(str(wk.ammo), 64, by + 88, 26, st_hud["accent2"])
            return

        if mode == "minimal":
            # Frameless floating giant speed + whisper-thin 3px hairlines bottom-left!
            y = sh - 104
            if in_car:
                hk.num(kmh, 22, y, 68, hk.TEXT)
                font.draw_text(TXT("hud.0011"), 28 + hk.num_w(kmh, 68), y + 42, 16, hk.DIM, True)
                hk.thin_bar(22, y + 72, 190, 4, hp, st_hud["accent2"] if hp > 0.25 else hk.RED)
                hk.thin_bar(22, y + 82, 190, 3, fu, hk.RED if fu < 0.15 else hk.TEXT)
            elif wk is not None:
                import actors as _a
                armed = wk.weapon in _a.WEAPONS and wk.ammo > 0
                gun = _a.WEAPONS[wk.weapon][0] if armed else unarmed
                font.draw_text(gun, 22, y + 36, 20, hk.TEXT, True)
                hk.thin_bar(22, y + 70, 190, 4, hp, st_hud["accent2"] if hp > 0.25 else hk.RED)
            return

        if mode == "classic_gta":
            # Health & fuel bars are already integrated under the bottom-left square minimap!
            # Bottom-right shows bold outlined speed or weapon badge.
            R = sw - 20
            if in_car:
                sp_s = f"{kmh} {TXT('hud.0011')}"
                self._big(sp_s, R - font.measure_text(sp_s, 36, True), sh - 78, 36, st_hud["accent2"])
                cn = font.fit(c.name, 16, 240)
                font.draw_text(cn, R - font.measure_text(cn, 16, True), sh - 38, 16, hk.TEXT, True)
            elif wk is not None:
                import actors as _a
                armed = wk.weapon in _a.WEAPONS and wk.ammo > 0
                self.weapon_icon(wk.weapon if armed else (tool or "fist"), R - 96, sh - 66, 36)
                if armed and wk.weapon not in _a.MELEE:
                    self._big(str(wk.ammo), R - 110 - font.measure_text(str(wk.ammo), 28, True), sh - 60, 28, hk.TEXT)
            return

        if mode == "arcade":
            # Bottom-right slanted neon RPM/chevron cluster (radar is top-left)!
            w, h = 290, 126
            x, y = sw - w - 20, sh - h - 16
            hk.panel(x, y, w, h, 0.95)
            if in_car:
                hk.num(kmh, x + 20, y + 4, 66, st_hud["accent"])
                font.draw_text(TXT("hud.0011"), x + 26 + hk.num_w(kmh, 66), y + 44, 17, st_hud["accent2"], True)
                hk.chevron_bar(x + 18, y + 80, w - 36, 13, hp, hk.health_col(hp), 12)
                hk.chevron_bar(x + 18, y + 100, w - 36, 10, fu, hk.RED if fu < 0.15 else st_hud["accent2"], 12)
            elif wk is not None:
                import actors as _a
                armed = wk.weapon in _a.WEAPONS and wk.ammo > 0
                self.weapon_icon(wk.weapon if armed else (tool or "fist"), x + 18, y + 18, 34)
                gun = _a.WEAPONS[wk.weapon][0] if armed else unarmed
                font.draw_text(font.fit(gun, 17, w - 130), x + 114, y + 22, 17, hk.TEXT, True)
                hk.chevron_bar(x + 18, y + 86, w - 36, 14, hp, hk.health_col(hp), 12)
            return

        # Classic Glass (0), Comic Pop (3), Phone OS (9): lower-left card shaped by hk.panel!
        x, w = 16, 300
        if in_car:
            btr = c.kind == vehicles.BTR
            h = 148 + (30 if btr else 0)
            y = sh - 16 - h
            hk.panel(x, y, w, h)
            hk.num(kmh, x + 18, y + 6, 70, hk.GOLD)
            font.draw_text(TXT("hud.0011"), x + 24 + hk.num_w(kmh, 70), y + 50, 18, hk.DIM, True)
            font.draw_text(font.fit(c.name, 16, w - 36), x + 18, y + 80, 16, hk.TEXT)
            hk.heart(x + 26, y + 112, 8, hk.health_col(hp) if hp > 0.25 or int(rl.get_time() * 4) & 1 else hk.RED)
            hk.seg_bar(x + 46, y + 106, w - 100, 12, hp, hk.health_col(hp), 16)
            pc = f"{int(max(0, c.health))}%"
            font.draw_text(pc, x + w - 16 - font.measure_text(pc, 15, True), y + 104, 15, hk.TEXT, True)
            low = fu < 0.15
            hk.fuel(x + 26, y + 134, 7, hk.RED if low else hk.GOLD)
            hk.thin_bar(x + 46, y + 131, w - 100, 6, fu, hk.RED if low else rl.Color(240, 170, 40, 255))
            fl = f"{int(fu * 100)}%" if fu > 0 else "ПРАЗНО!"
            font.draw_text(fl, x + w - 16 - font.measure_text(fl, 14, True), y + 126, 14, hk.RED if low else hk.DIM, True)
            if btr:
                hk.num(f"30 мм: {getattr(c, 'ammo', 0)}", x + 18, y + h - 34, 26, rl.Color(255, 230, 140, 255))
            return
        y = sh - 16 - 116
        hk.panel(x, y, w, 116)
        font.draw_text(TXT("hud.0014"), x + 16, y + 8, 13, hk.DIM, True)
        if wk is None:
            return
        import actors as _a
        armed = wk.weapon in _a.WEAPONS and wk.ammo > 0
        self.weapon_icon(wk.weapon if armed else (tool or "fist"), x + 14, y + 28, 36)
        gun = (_a.WEAPONS[wk.weapon][0] if armed else unarmed)
        font.draw_text(font.fit(gun, 17, w - 150), x + 118, y + 28, 17, hk.TEXT, True)
        if armed and wk.weapon not in _a.MELEE:
            hk.num(str(wk.ammo), x + 118, y + 46, 30, hk.GOLD)
        else:
            font.draw_text("[Ctrl]" if not armed else "[Tab]", x + 118, y + 52, 15, hk.DIM)
        hk.heart(x + 26, y + 98, 8, hk.health_col(hp) if hp > 0.25 or int(rl.get_time() * 4) & 1 else hk.RED)
        hk.seg_bar(x + 46, y + 92, w - 100, 12, hp, hk.health_col(hp), 16)
        pc = f"{int(max(0, wk.health))}%"
        font.draw_text(pc, x + w - 16 - font.measure_text(pc, 15, True), y + 90, 15, hk.TEXT, True)

    @staticmethod
    def _arrow(qx, qy, ang, s):
        """The player's arrowhead (points where they face), red with a white rim so it reads on any map colour."""
        for k, col in ((1.35, rl.Color(255, 255, 255, 255)), (1.0, rl.Color(230, 40, 40, 255))):
            tip = rl.Vector2(qx + math.cos(ang) * s * k, qy + math.sin(ang) * s * k)
            l_ = rl.Vector2(qx + math.cos(ang + 2.45) * s * 0.85 * k, qy + math.sin(ang + 2.45) * s * 0.85 * k)
            r_ = rl.Vector2(qx + math.cos(ang - 2.45) * s * 0.85 * k, qy + math.sin(ang - 2.45) * s * 0.85 * k)
            n_ = rl.Vector2(qx - math.cos(ang) * s * 0.3 * k, qy - math.sin(ang) * s * 0.3 * k)
            for tri in ((tip, r_, n_), (tip, n_, l_)):
                rl.draw_triangle(tri[0], tri[1], tri[2], col)
                rl.draw_triangle(tri[0], tri[2], tri[1], col)

    def _street_at(self, x, y):
        """Name of the nearest named street within a few metres of (x, y), else ''."""
        W = self.w
        sg, best, name = W.sg, 6.0, ""
        seen = set()
        drive_cells = W.drive_cells
        edges = W.edges
        roads = W.roads
        for cx in range(int((x - 12) // sg), int((x + 12) // sg) + 1):
            for cy in range(int((y - 12) // sg), int((y + 12) // sg) + 1):
                cell = drive_cells.get((cx, cy))
                if not cell:
                    continue
                for ei in cell:
                    if ei in seen:
                        continue
                    seen.add(ei)
                    e = edges[ei]
                    ri = e.get("road")
                    if ri is None:
                        continue
                    nm = roads[ri].get("name")
                    if not nm:
                        continue
                    hw = e["w"] * 0.5
                    lim = best + hw
                    lim2 = lim * lim
                    p = e["pts"]
                    ax, ay = p[0]
                    for k in range(1, len(p)):
                        bx, by = p[k]
                        dx, dy = bx - ax, by - ay
                        l2 = dx * dx + dy * dy
                        if l2 > 1e-9:
                            t = ((x - ax) * dx + (y - ay) * dy) / l2
                            if t < 0.0:
                                t = 0.0
                            elif t > 1.0:
                                t = 1.0
                            ex_, ey_ = x - ax - dx * t, y - ay - dy * t
                        else:
                            ex_, ey_ = x - ax, y - ay
                        d2 = ex_ * ex_ + ey_ * ey_
                        if d2 < lim2:
                            d = math.sqrt(d2) - hw
                            if d < best:
                                best, name = d, nm
                                lim = best + hw
                                lim2 = lim * lim if lim > 0.0 else 0.0
                        ax, ay = bx, by
                    if best <= 0.0:
                        return name
        return name if best < 6.0 else ""

    def _street_label(self, fx, fy, sw, sh):
        """Quiet street-name caption; a new name must hold 0.8 s to replace the shown one, a gap holds it 3 s (no flicker)."""
        dt = min(rl.get_frame_time(), 0.1)
        st = self.__dict__.setdefault("_st", {"shown": "", "cand": "", "ct": 0.0, "gap": 0.0, "a": 0.0, "q": 0.0})
        st["q"] -= dt
        if st["q"] <= 0:
            st["q"] = 0.25
            nm = self._street_at(fx, fy)
            if nm == st["cand"]:
                st["ct"] += 0.25
            else:
                st["cand"], st["ct"] = nm, 0.0
            if nm and nm == st["shown"]:
                st["gap"] = 0.0
            elif nm and (st["ct"] >= 0.8 or not st["shown"]):
                st["shown"], st["gap"] = nm, 0.0
            elif not nm:
                st["gap"] += 0.25
        want = 1.0 if st["shown"] and st["gap"] < 3.0 else 0.0
        st["a"] += max(-dt, min(dt, want - st["a"]))
        if st["a"] > 0.01 and st["shown"]:
            wpx = font.measure_text(st["shown"], 20)
            x, y = sw // 2 - wpx // 2, sh - 66
            hk.panel(x - 16, y - 6, wpx + 32, 34, st["a"], 0.5)
            tc = hk.TEXT
            font.draw_text(st["shown"], x, y, 20, rl.Color(tc.r, tc.g, tc.b, int(235 * st["a"])))

    def _pois_near(self, fx, fy):
        """The POIs within 400 m of (fx, fy), in list order (numpy prefilter: the list has thousands of entries)."""
        if self._poi_key != (id(self.pois), len(self.pois)):
            self._poi_key = (id(self.pois), len(self.pois))
            self._poi_xy = np.array([(p[0], p[1]) for p in self.pois], np.float64).reshape(-1, 2)
        a = self._poi_xy
        idx = np.nonzero((np.abs(a[:, 0] - fx) < 400) & (np.abs(a[:, 1] - fy) < 400))[0]
        return [self.pois[i] for i in idx]

    def _menu(self, sim, sw, sh):
        items = vehicles.KIOSK_MENU
        w, h = 430, 40 + 30 * len(items)
        x, y = sw // 2 - w // 2, sh - h - 140
        rl.draw_rectangle_rounded(rl.Rectangle(x, y, w, h), 0.08, 6, rl.Color(10, 10, 14, 215))
        font.draw_text(TXT("hud.0020"), x + 14, y + 8, 22, rl.Color(250, 214, 80, 255))
        for i, (name, price, heal) in enumerate(items):
            ok = sim.money >= price
            col = rl.Color(235, 235, 235, 255) if ok else rl.Color(150, 150, 150, 255)
            font.draw_text(f"[{i + 1}] {name}", x + 14, y + 40 + i * 30, 20, col)
            font.draw_text((f'{price}' + TXT("hud.0021") + f'{heal}'), x + w - 140, y + 40 + i * 30, 20, rl.Color(130, 230, 140, 255) if ok else col)

    def weapon_icon(self, kind, x, y, h):
        """Side-view icon of a weapon (same boxes as the 3D model) in a dark plate; x, y = top-left, h = plate height."""
        bx = weaponart.BOXES.get(kind)
        w = int(h * 2.6)
        rl.draw_rectangle_rounded(rl.Rectangle(x, y, w, h), 0.2, 6, rl.Color(255, 255, 255, 22))
        rl.draw_rectangle_rounded_lines_ex(rl.Rectangle(x, y, w, h), 0.2, 6, 1.0, rl.Color(250, 220, 80, 170))
        if kind in fieldgear.NAMES:
            icon = self.gear_icons.get(kind)
            if icon:
                rl.draw_texture_pro(icon.texture, rl.Rectangle(0,0,320,-160),
                                    rl.Rectangle(x+w/2-h,y,2*h,h), rl.Vector2(0,0), 0, rl.WHITE)
            return
        if kind == "fist":
            rl.draw_rectangle(x + w // 2 - h // 5, y + h // 4, h * 2 // 5, h // 2, rl.Color(226, 178, 140, 255))
            return
        if not bx:
            return
        x0 = min(b[0] for b in bx); x1 = max(b[0] + b[2] for b in bx)
        y0 = min(b[1] for b in bx); y1 = max(b[1] + b[3] for b in bx)
        k = min((w - 8) / (x1 - x0), (h - 8) / (y1 - y0))
        ox = x + (w - (x1 - x0) * k) / 2
        oy = y + (h - (y1 - y0) * k) / 2
        for bxx, byy, bw, bh, c in bx:
            rl.draw_rectangle(int(ox + (bxx - x0) * k), int(oy + (y1 - byy - bh) * k), max(1, int(bw * k)), max(1, int(bh * k)),
                              rl.Color(min(255, c[0] + 50), min(255, c[1] + 50), min(255, c[2] + 50), 255))

    @staticmethod
    def _bar(x, y, w, h, f, col):
        rl.draw_rectangle(x, y, w, h, rl.Color(30, 30, 36, 220))
        rl.draw_rectangle(x, y, int(w * max(0.0, min(1.0, f))), h, col)
        rl.draw_rectangle_lines(x, y, w, h, rl.Color(200, 200, 200, 160))
