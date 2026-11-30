"""HUD of the wanted level (wanted.py): the six stars under the stats panel, a bar while you hide, blips on the minimap."""
import math

import pyray as rl

import font
import hudkit as hk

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
    """Right edge, under the stats card (top = its bottom edge): six stars in a row, then what the cops are doing."""
    wd = getattr(sim, "wanted", None)
    if wd is None or not wd.active or wd.level <= 0:
        return
    search = wd.state == "search"
    blink = search and int(wd.flash * 4.0) % 2 == 0
    r, gap = 13.0, 40.0
    W = 6 * gap + 12
    x = sw - 16 - W
    hk.panel(x, top + 8, W, 74, 0.9)
    y = top + 8 + 26
    for i in range(6):
        cx = x + 6 + gap / 2 + i * gap
        if i < wd.level:
            _star(cx, y + 2, r + 3, RIM)
            _star(cx, y, r + 1, LOOKING if blink else GOLD)
        else:
            _star(cx, y, r, GOLD_DIM)
    label = TXT_SEARCH if search else TXT_CHASE
    col = LOOKING if search else rl.Color(255, 110, 90, 255)
    font.draw_text(label, int(x + 16), int(top + 8 + 50), 15, col, True)
    if search:                                                  # stay hidden until it fills: the stars go
        bx, bw = x + 16 + font.measure_text(label, 15, True) + 12, W - 32 - font.measure_text(label, 15, True) - 12
        hk.thin_bar(int(bx), int(top + 8 + 56), int(bw), 6, wd.evade_fraction(), LOOKING)
    elif int(wd.flash * 3.0) % 2 == 0:                          # the chase label pulses red/blue like a light bar
        rl.draw_rectangle(int(x + W - 60), int(top + 8 + 56), 44, 4, rl.Color(255, 60, 50, 255))
    else:
        rl.draw_rectangle(int(x + W - 60), int(top + 8 + 56), 44, 4, rl.Color(60, 110, 255, 255))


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


GLOW_S = 1.8                                     # how long a police shout leaves its edge glow
GLOW = (50, 120, 255)


def draw_glow(glows, cam, sw, sh, now):
    """A blue glow on the screen edge facing whoever from the police just shouted at you (a fainter one when the shouter is on screen)."""
    glows[:] = [g for g in glows if now - g[2] < GLOW_S][-6:]
    for x, y, t0 in glows:
        a = 1.0 - (now - t0) / GLOW_S
        sp = rl.get_world_to_screen(rl.Vector3(x, 1.5, y), cam)
        ux, uy = (sp.x - sw / 2) / (sw / 2), (sp.y - sh / 2) / (sh / 2)
        inside = abs(ux) < 0.92 and abs(uy) < 0.92
        k = a * (0.7 if inside else 1.0)
        for span, w_k in ((0.30, 0.5), (0.5, 0.35), (0.75, 0.2)):          # three soft layers: strongest near the shouter's side
            col = rl.Color(GLOW[0], GLOW[1], GLOW[2], int(255 * min(1.0, k * 0.8)))
            clear = rl.Color(GLOW[0], GLOW[1], GLOW[2], 0)
            if abs(ux) >= abs(uy):
                th, ln = int(sw * 0.16 * (1.0 + w_k)), sh * span
                cy = max(ln / 2, min(sh - ln / 2, sp.y))
                if ux > 0:
                    rl.draw_rectangle_gradient_ex(rl.Rectangle(sw - th, cy - ln / 2, th, ln), clear, clear, col, col)
                else:
                    rl.draw_rectangle_gradient_ex(rl.Rectangle(0, cy - ln / 2, th, ln), col, col, clear, clear)
            else:
                th, ln = int(sh * 0.2 * (1.0 + w_k)), sw * span
                cx = max(ln / 2, min(sw - ln / 2, sp.x))
                if uy > 0:
                    rl.draw_rectangle_gradient_ex(rl.Rectangle(cx - ln / 2, sh - th, ln, th), clear, col, col, clear)
                else:
                    rl.draw_rectangle_gradient_ex(rl.Rectangle(cx - ln / 2, 0, ln, th), col, clear, clear, col)
