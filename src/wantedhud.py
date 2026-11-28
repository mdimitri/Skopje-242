"""HUD of the wanted level (wanted.py): the six stars under the stats panel, a bar while you hide, blips on the minimap."""
import math

import pyray as rl

import font

GOLD = rl.Color(255, 205, 40, 255)
GOLD_DIM = rl.Color(255, 205, 40, 70)
RIM = rl.Color(20, 16, 6, 230)
LOOKING = rl.Color(120, 175, 255, 255)           # search phase: the earned stars flash between gold and this
TXT_CHASE = "ПОТЕРА"
TXT_SEARCH = "СЕ КРИЕШ"


def _star(cx, cy, r, col):
    """Five-pointed star, filled (a fan of triangles drawn both ways round, so the winding never matters)."""
    pts = []
    for i in range(10):
        a = -math.pi / 2 + i * math.pi / 5
        rr = r if i % 2 == 0 else r * 0.42
        pts.append(rl.Vector2(cx + math.cos(a) * rr, cy + math.sin(a) * rr))
    c = rl.Vector2(cx, cy)
    for i in range(10):
        p, q = pts[i], pts[(i + 1) % 10]
        rl.draw_triangle(c, p, q, col)
        rl.draw_triangle(c, q, p, col)


def draw_stars(sim, sw, top):
    """Right edge, under the stats panel (top = its bottom edge)."""
    wd = getattr(sim, "wanted", None)
    if wd is None or not wd.active or wd.level <= 0:
        return
    search = wd.state == "search"
    blink = search and int(wd.flash * 4.0) % 2 == 0
    r, gap = 15.0, 36.0
    x0 = sw - 12 - 6 * gap + gap / 2
    y = top + 28
    rl.draw_rectangle_rounded(rl.Rectangle(sw - 10 - 6 * gap - 4, top + 4, 6 * gap + 8, 78), 0.18, 6, rl.Color(10, 10, 14, 170))
    for i in range(6):
        cx = x0 + i * gap
        if i < wd.level:
            _star(cx, y, r + 2.5, RIM)
            _star(cx, y, r, LOOKING if blink else GOLD)
        else:
            _star(cx, y, r, GOLD_DIM)
    label = TXT_SEARCH if search else TXT_CHASE
    col = LOOKING if search else rl.Color(255, 110, 90, 255)
    font.draw_text(label, int(sw - 10 - 6 * gap), int(top + 52), 18, col)
    if search:                                                  # stay hidden until it fills: the stars go
        bx, bw = sw - 10 - 6 * gap + 110, 6 * gap - 118
        rl.draw_rectangle(int(bx), int(top + 58), int(bw), 8, rl.Color(255, 255, 255, 50))
        rl.draw_rectangle(int(bx), int(top + 58), int(bw * wd.evade_fraction()), 8, LOOKING)


def draw_blips(sim, to_mm, inside, mcx, mcy, mr):
    """Minimap: police and army vehicles (red/blue flashing, army green), helicopters (ring), roadblocks, the search area."""
    wd = getattr(sim, "wanted", None)
    if wd is None or not wd.active or wd.level <= 0:
        return
    phase = int(wd.flash * 4.0) & 1
    if wd.state == "search":
        qx, qy = to_mm(*wd.last_seen)
        qx2, _ = to_mm(wd.last_seen[0] + 70.0, wd.last_seen[1])
        rr = abs(qx2 - qx)
        if rr > 4 and (qx - mcx) ** 2 + (qy - mcy) ** 2 < (mr + rr) ** 2:
            rl.draw_ring(rl.Vector2(qx, qy), max(0.0, rr - 2), rr, 0, 360, 48, rl.Color(120, 175, 255, 150 if phase else 80))
    for u in wd.units:
        if u.role == "block":
            if u.centre is not None:
                qx, qy = to_mm(*u.centre)
                if inside(qx, qy):
                    rl.draw_rectangle_v(rl.Vector2(qx - 3, qy - 3), rl.Vector2(7, 7), rl.Color(255, 60, 50, 255) if phase else rl.Color(60, 110, 255, 255))
            continue
        b = u.body
        if b is None or not b.alive:
            continue
        qx, qy = to_mm(b.x, b.y)
        if u.role == "heli":
            if not inside(qx, qy):
                d = math.hypot(qx - mcx, qy - mcy) or 1.0
                qx, qy = mcx + (qx - mcx) / d * (mr - 6), mcy + (qy - mcy) / d * (mr - 6)
            rl.draw_circle_v(rl.Vector2(qx, qy), 6.5, rl.WHITE)
            rl.draw_circle_v(rl.Vector2(qx, qy), 4.5, rl.Color(255, 60, 50, 255) if phase else rl.Color(60, 110, 255, 255))
        elif inside(qx, qy):
            col = rl.Color(120, 150, 70, 255) if u.role in ("army", "apc") else (rl.Color(255, 60, 50, 255) if phase else rl.Color(60, 110, 255, 255))
            rl.draw_circle_v(rl.Vector2(qx, qy), 4.0 if u.role != "apc" else 5.5, rl.WHITE)
            rl.draw_circle_v(rl.Vector2(qx, qy), 2.8 if u.role != "apc" else 4.2, col)
