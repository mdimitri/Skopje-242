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
TXT_CLEAR = "БЕЗ ПОТЕРА"

# Center-pop -> edge-glide animation state whenever wanted level increases or decreases
_ANIM_POP = 0.22                                # pop-in at screen center
_ANIM_HOLD = 0.90                               # hold enlarged in the center
_ANIM_GLIDE = 0.93                              # smooth glide back to docked edge position
_ANIM_TOTAL = _ANIM_POP + _ANIM_HOLD + _ANIM_GLIDE
_ANIM_SCALE = 1.75
_anim = {"id": None, "level": None, "t0": -100.0, "prev": 0, "new": 0}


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


def _with_alpha(col, mul):
    return rl.Color(col.r, col.g, col.b, max(0, min(255, int(round(col.a * mul)))))


def draw_stars(sim, sw, top, sh=None):
    """Right edge, under the stats card (top = its bottom edge): six stars in a row, then what the cops are doing.
    Whenever the wanted level increases or decreases, pops up larger in the center and glides smoothly back to the edge."""
    wd = getattr(sim, "wanted", None)
    if wd is None:
        return
    now = rl.get_time()
    cur_level = wd.level if (wd.active and wd.level > 0) else 0
    wd_id = id(wd)
    if _anim["id"] != wd_id:
        _anim["id"] = wd_id
        _anim["level"] = cur_level
        _anim["t0"] = -100.0
        _anim["prev"] = cur_level
        _anim["new"] = cur_level
    elif cur_level != _anim["level"]:
        _anim["prev"] = _anim["level"]
        _anim["new"] = cur_level
        _anim["level"] = cur_level
        _anim["t0"] = now

    elapsed = now - _anim["t0"]
    animating = 0.0 <= elapsed < _ANIM_TOTAL
    if cur_level <= 0 and not animating:
        return

    if sh is None:
        sh = rl.get_screen_height()

    base_r, base_gap = 13.0, 40.0
    base_w, base_h = 6 * base_gap + 12.0, 74.0
    dock_cx = sw - 16.0 - base_w * 0.5
    dock_cy = top + 8.0 + base_h * 0.5
    mid_cx = sw * 0.5
    mid_cy = sh * 0.34

    sc = 1.0
    cx_box, cy_box = dock_cx, dock_cy
    alpha = 1.0
    if animating:
        if elapsed < _ANIM_POP:
            u = elapsed / _ANIM_POP
            # Smooth ease-out with slight overshoot
            overshoot = 1.0 + 2.2 * (u - 1.0) ** 3 + 1.2 * (u - 1.0) ** 2
            sc = 0.65 + (_ANIM_SCALE - 0.65) * overshoot
            cx_box, cy_box = mid_cx, mid_cy
            alpha = min(1.0, u * 2.5)
        elif elapsed < _ANIM_POP + _ANIM_HOLD:
            sc = _ANIM_SCALE
            cx_box, cy_box = mid_cx, mid_cy
        else:
            u = (elapsed - _ANIM_POP - _ANIM_HOLD) / _ANIM_GLIDE
            e = u * u * (3.0 - 2.0 * u)
            sc = _ANIM_SCALE + (1.0 - _ANIM_SCALE) * e
            cx_box = mid_cx + (dock_cx - mid_cx) * e
            cy_box = mid_cy + (dock_cy - mid_cy) * e
            if cur_level <= 0:
                alpha = max(0.0, 1.0 - e)

    W = base_w * sc
    H = base_h * sc
    x = cx_box - W * 0.5
    y_top = cy_box - H * 0.5
    r = base_r * sc
    gap = base_gap * sc

    search = wd.state == "search" and cur_level > 0
    blink = search and int(wd.flash * 4.0) % 2 == 0
    hk.panel(int(x), int(y_top), int(W), int(H), 0.9 * alpha)
    y = y_top + 26.0 * sc

    increased = _anim["new"] > _anim["prev"]
    pulse = 1.0 + 0.18 * math.sin(elapsed * 16.0) if (animating and elapsed < _ANIM_POP + _ANIM_HOLD) else 1.0
    for i in range(6):
        cx = x + 6.0 * sc + gap * 0.5 + i * gap
        if i < cur_level:
            is_new = animating and increased and i >= _anim["prev"]
            sr = r * (pulse if is_new else 1.0)
            _star(cx, y + 2.0 * sc, sr + 3.0 * sc, _with_alpha(RIM, alpha))
            _star(cx, y, sr + 1.0 * sc, _with_alpha(LOOKING if blink else GOLD, alpha))
        else:
            # Briefly show fading ghost on lost star(s) when wanted level decreases
            if animating and not increased and i < _anim["prev"] and elapsed < _ANIM_POP + _ANIM_HOLD:
                fade_lost = max(0.0, 1.0 - elapsed / (_ANIM_POP + _ANIM_HOLD))
                _star(cx, y, r * (1.0 + 0.15 * fade_lost), _with_alpha(LOOKING, fade_lost * alpha))
            else:
                _star(cx, y, r, _with_alpha(GOLD_DIM, alpha))

    fs = max(12, int(round(15.0 * sc)))
    if cur_level <= 0:
        label = TXT_CLEAR
        col = _with_alpha(LOOKING, alpha)
    elif search:
        label = TXT_SEARCH
        col = _with_alpha(LOOKING, alpha)
    else:
        label = TXT_CHASE
        col = _with_alpha(rl.Color(255, 110, 90, 255), alpha)
    font.draw_text(label, int(x + 16.0 * sc), int(y_top + 50.0 * sc), fs, col, True)
    if cur_level > 0:
        if search:                                              # stay hidden until it fills: the stars go
            tw_l = font.measure_text(label, fs, True)
            bx = x + 16.0 * sc + tw_l + 12.0 * sc
            bw = W - 32.0 * sc - tw_l - 12.0 * sc
            hk.thin_bar(int(bx), int(y_top + 56.0 * sc), max(4, int(bw)), max(4, int(round(6.0 * sc))), wd.evade_fraction(), _with_alpha(LOOKING, alpha))
        elif int(wd.flash * 3.0) % 2 == 0:                      # the chase label pulses red/blue like a light bar
            rl.draw_rectangle(int(x + W - 60.0 * sc), int(y_top + 56.0 * sc), max(6, int(round(44.0 * sc))), max(3, int(round(4.0 * sc))), _with_alpha(rl.Color(255, 60, 50, 255), alpha))
        else:
            rl.draw_rectangle(int(x + W - 60.0 * sc), int(y_top + 56.0 * sc), max(6, int(round(44.0 * sc))), max(3, int(round(4.0 * sc))), _with_alpha(rl.Color(60, 110, 255, 255), alpha))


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
