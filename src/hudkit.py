"""10 genuinely distinct in-game HUD styles & layouts (not just recolors).

Each style defines its own visual architecture, panel geometry, minimap shape &
corner, speedometer/vitals instrument design, and palette:
  0: Класичен (Стакло)        — Dark glass cards, circular BR radar, digital speed BL
  1: Спортски тахометар       — Analog 240° radial needle dial BR, circular radar BL, top telemetry bar
  2: Кибер-дигитален          — 45°-chamfered visor pods, square TL radar, bottom-center cockpit bar
  3: Стрип-роман (Поп-Арт)    — Skewed parallelogram cards, thick ink & shadow, square comic BR map
  4: Југо 80-ти (Табла)       — Full-width lower dashboard binnacle, amber LED bars, recessed CRT map
  5: Тактички МВР             — Corner brackets, live rotating top compass tape, vertical bars, TL grid map
  6: Минимал (Кино)           — Frameless floating typography, hairline gauges, ultra-clean BR circle map
  7: Класик 2000-ти (GTA)     — Square BL minimap with integrated health/fuel bars underneath, big TR cash
  8: Аркаден тркач (Дрифт)    — Slanted RPM/chevron boost cluster BR, circular TL radar, angled pills
  9: Скопје ОС (Телефон)      — Daylight rounded pills, top-left status island, Waze-style GPS card BR
"""
import math

import pyray as rl

import font


def _c(r, g, b, a=255):
    return rl.Color(int(r), int(g), int(b), int(a))


STYLES = (
    {
        "name": "Класичен (Стакло)",
        "desc": "Темен стаклен панел, кружна минимапа долу десно, дигитален брзиномер долу лево",
        "mode": "glass",
        "map_pos": "br",
        "map_shape": "circle",
        "bg": _c(12, 14, 20, 186),
        "border": _c(255, 255, 255, 36),
        "accent": _c(255, 205, 64, 255),
        "accent2": _c(120, 224, 138, 255),
        "text": _c(244, 244, 240, 255),
        "dim": _c(188, 192, 204, 215),
        "track": _c(255, 255, 255, 36),
        "shadow": _c(0, 0, 0, 110),
        "light": False,
    },
    {
        "name": "Спортски тахометар",
        "desc": "Аналоген кружен брзиномер со стрелка долу десно, радар долу лево и горна лента",
        "mode": "sports",
        "map_pos": "bl",
        "map_shape": "circle",
        "bg": _c(14, 16, 22, 214),
        "border": _c(235, 64, 52, 200),
        "accent": _c(255, 76, 56, 255),
        "accent2": _c(255, 210, 64, 255),
        "text": _c(248, 248, 250, 255),
        "dim": _c(180, 186, 200, 220),
        "track": _c(255, 255, 255, 42),
        "shadow": _c(0, 0, 0, 150),
        "light": False,
    },
    {
        "name": "Кибер-дигитален",
        "desc": "Засечени футуристички рамки, квадратен радар горе лево и централен кокпит долу",
        "mode": "cyber",
        "map_pos": "tl",
        "map_shape": "chamfer",
        "bg": _c(8, 14, 30, 214),
        "border": _c(0, 226, 255, 225),
        "accent": _c(255, 52, 150, 255),
        "accent2": _c(0, 234, 255, 255),
        "text": _c(232, 248, 255, 255),
        "dim": _c(134, 192, 224, 220),
        "track": _c(0, 226, 255, 42),
        "shadow": _c(255, 40, 140, 80),
        "light": False,
    },
    {
        "name": "Стрип-роман (Поп-Арт)",
        "desc": "Закосени стрип-панели со дебел црн раб, сенка и квадратна стрип-мапа",
        "mode": "comic",
        "map_pos": "br",
        "map_shape": "square",
        "bg": _c(255, 248, 230, 244),
        "border": _c(16, 12, 20, 255),
        "accent": _c(244, 52, 100, 255),
        "accent2": _c(255, 198, 28, 255),
        "text": _c(18, 14, 24, 255),
        "dim": _c(76, 68, 84, 235),
        "track": _c(24, 20, 30, 44),
        "shadow": _c(16, 12, 20, 225),
        "light": True,
    },
    {
        "name": "Југо 80-ти (Табла)",
        "desc": "Комплетна долна инструмент-табла со портокалови LED барови и вграден CRT радар",
        "mode": "retro",
        "map_pos": "br",
        "map_shape": "square",
        "bg": _c(24, 20, 16, 238),
        "border": _c(156, 134, 102, 210),
        "accent": _c(255, 146, 36, 255),
        "accent2": _c(255, 210, 74, 255),
        "text": _c(255, 220, 154, 255),
        "dim": _c(196, 156, 102, 220),
        "track": _c(255, 146, 36, 40),
        "shadow": _c(0, 0, 0, 180),
        "light": False,
    },
    {
        "name": "Тактички МВР",
        "desc": "Без кутии — нишански загради, жив компас горе, вертикални барови и радар горе лево",
        "mode": "tactical",
        "map_pos": "tl",
        "map_shape": "square",
        "bg": _c(12, 22, 16, 184),
        "border": _c(92, 236, 148, 220),
        "accent": _c(92, 236, 148, 255),
        "accent2": _c(255, 198, 62, 255),
        "text": _c(222, 252, 230, 255),
        "dim": _c(136, 198, 156, 220),
        "track": _c(92, 236, 148, 40),
        "shadow": _c(0, 0, 0, 115),
        "light": False,
    },
    {
        "name": "Минимал (Кино)",
        "desc": "Чисти лебдечки бројки без тешки кутии, тенки линии и тивка кружна минимапа",
        "mode": "minimal",
        "map_pos": "br",
        "map_shape": "circle",
        "bg": _c(12, 14, 20, 108),
        "border": _c(255, 255, 255, 42),
        "accent": _c(255, 255, 255, 248),
        "accent2": _c(124, 226, 178, 255),
        "text": _c(250, 250, 252, 255),
        "dim": _c(212, 216, 226, 220),
        "track": _c(255, 255, 255, 36),
        "shadow": _c(0, 0, 0, 55),
        "light": False,
    },
    {
        "name": "Класик 2000-ти (GTA)",
        "desc": "Квадратна минимапа долу лево со барови за здравје и гориво под неа, големи пари горе десно",
        "mode": "classic_gta",
        "map_pos": "bl",
        "map_shape": "square",
        "bg": _c(10, 12, 16, 205),
        "border": _c(22, 24, 28, 255),
        "accent": _c(102, 214, 112, 255),
        "accent2": _c(255, 196, 56, 255),
        "text": _c(244, 244, 240, 255),
        "dim": _c(184, 190, 200, 220),
        "track": _c(255, 255, 255, 42),
        "shadow": _c(0, 0, 0, 175),
        "light": False,
    },
    {
        "name": "Аркаден тркач (Дрифт)",
        "desc": "Закосен неонски RPM и шеврон барови долу десно, кружен радар горе лево",
        "mode": "arcade",
        "map_pos": "tl",
        "map_shape": "circle",
        "bg": _c(22, 10, 34, 214),
        "border": _c(255, 64, 164, 225),
        "accent": _c(255, 214, 46, 255),
        "accent2": _c(0, 232, 220, 255),
        "text": _c(252, 246, 255, 255),
        "dim": _c(200, 174, 224, 225),
        "track": _c(255, 255, 255, 42),
        "shadow": _c(10, 0, 24, 175),
        "light": False,
    },
    {
        "name": "Скопје ОС (Телефон)",
        "desc": "Светли заоблени картички, горен статус-остров и GPS навигација како на телефон",
        "mode": "phone",
        "map_pos": "br",
        "map_shape": "rounded_sq",
        "bg": _c(248, 248, 252, 236),
        "border": _c(196, 204, 218, 235),
        "accent": _c(36, 118, 246, 255),
        "accent2": _c(30, 168, 96, 255),
        "text": _c(22, 26, 36, 255),
        "dim": _c(102, 110, 128, 230),
        "track": _c(24, 34, 56, 34),
        "shadow": _c(14, 20, 36, 72),
        "light": True,
    },
)

STYLE_NAMES = [s["name"] for s in STYLES]

INK = STYLES[0]["bg"]
INK_HI = STYLES[0]["border"]
TEXT = STYLES[0]["text"]
DIM = STYLES[0]["dim"]
GOLD = STYLES[0]["accent"]
GREEN = _c(120, 224, 138, 255)
RED = _c(244, 84, 70, 255)
BLUE = _c(110, 170, 255, 255)
TRACK = STYLES[0]["track"]

_cur_idx = 0
_cur = STYLES[0]


def set_style(idx):
    """Activate one of the 10 HUD styles (0..9)."""
    global _cur_idx, _cur, INK, INK_HI, TEXT, DIM, GOLD, TRACK, GREEN
    i = max(0, min(len(STYLES) - 1, int(idx)))
    _cur_idx = i
    _cur = STYLES[i]
    INK = _cur["bg"]
    INK_HI = _cur["border"]
    TEXT = _cur["text"]
    DIM = _cur["dim"]
    GOLD = _cur["accent"]
    TRACK = _cur["track"]
    GREEN = _c(26, 138, 72, 255) if _cur["light"] else _c(120, 224, 138, 255)


def get_style():
    return _cur


def style_index():
    return _cur_idx


def _scale_a(col, a):
    return _c(col.r, col.g, col.b, max(0, min(255, int(col.a * a))))


def _quad(pts, col):
    v = [rl.Vector2(float(px), float(py)) for px, py in pts]
    for tri in ((0, 1, 2), (0, 2, 3)):
        rl.draw_triangle(v[tri[0]], v[tri[1]], v[tri[2]], col)
        rl.draw_triangle(v[tri[0]], v[tri[2]], v[tri[1]], col)


def skew_rect(x, y, w, h, k, col):
    """Filled parallelogram skewed by `k` px at the top."""
    _quad([(x + k, y), (x + w + k, y), (x + w, y + h), (x, y + h)], col)


def skew_lines(x, y, w, h, k, col, thick=2.0):
    pts = [(x + k, y), (x + w + k, y), (x + w, y + h), (x, y + h)]
    for i in range(4):
        p0, p1 = pts[i], pts[(i + 1) % 4]
        rl.draw_line_ex(rl.Vector2(float(p0[0]), float(p0[1])), rl.Vector2(float(p1[0]), float(p1[1])), thick, col)


def chamfer_panel(x, y, w, h, cut=12, bg=None, border=None, accent=None, a=1.0):
    """Octagonal / 45°-chamfered cyberpunk panel."""
    x, y, w, h = float(x), float(y), float(w), float(h)
    c = min(float(cut), w * 0.25, h * 0.25)
    bg = _scale_a(_cur["bg"] if bg is None else bg, a)
    bd = _scale_a(_cur["border"] if border is None else border, a)
    ac = _scale_a(_cur["accent"] if accent is None else accent, a)
    pts = [
        (x + c, y), (x + w - c, y), (x + w, y + c), (x + w, y + h - c),
        (x + w - c, y + h), (x + c, y + h), (x, y + h - c), (x, y + c),
    ]
    cx, cy = rl.Vector2(x + w * 0.5, y + h * 0.5), None
    for i in range(len(pts)):
        p0 = rl.Vector2(*pts[i])
        p1 = rl.Vector2(*pts[(i + 1) % len(pts)])
        rl.draw_triangle(cx, p0, p1, bg)
        rl.draw_triangle(cx, p1, p0, bg)
    for i in range(len(pts)):
        rl.draw_line_ex(rl.Vector2(*pts[i]), rl.Vector2(*pts[(i + 1) % len(pts)]), 1.8, bd)
    rl.draw_line_ex(rl.Vector2(x + c + 4, y + 2), rl.Vector2(x + c + max(16.0, w * 0.32), y + 2), 2.5, ac)


def panel(x, y, w, h, a=1.0, round_=0.22):
    """Draw a HUD panel matching the active HUD style."""
    x, y, w, h = int(x), int(y), int(w), int(h)
    st = _cur
    mode = st["mode"]
    bg = _scale_a(st["bg"], a)
    bd = _scale_a(st["border"], a)
    ac = _scale_a(st["accent"], a)
    sh = _scale_a(st["shadow"], a)

    if mode == "comic":
        skew_rect(x + 5, y + 5, w, h, -8, sh)
        skew_rect(x, y, w, h, -8, bg)
        skew_rect(x, y, w, 5, -1, ac)
        skew_lines(x, y, w, h, -8, bd, 2.5)
    elif mode == "cyber":
        chamfer_panel(x, y, w, h, 10, a=a)
    elif mode == "arcade":
        skew_rect(x + 3, y + 3, w, h, -10, sh)
        skew_rect(x, y, w, h, -10, bg)
        skew_lines(x, y, w, h, -10, bd, 2.0)
        skew_rect(x + 2, y, 5, h, -10, ac)
    elif mode == "retro":
        rl.draw_rectangle(x + 2, y + 2, w, h, sh)
        rl.draw_rectangle(x, y, w, h, bg)
        rl.draw_rectangle_lines_ex(rl.Rectangle(x, y, w, h), 2.0, bd)
        rl.draw_rectangle(x + 2, y + 2, w - 4, 2, _scale_a(ac, 0.7))
    elif mode == "tactical":
        rl.draw_rectangle(x, y, w, h, bg)
        cl = min(14, max(6, min(w, h) // 4))
        for cx0, cy0, dx, dy in ((x, y, 1, 1), (x + w, y, -1, 1), (x, y + h, 1, -1), (x + w, y + h, -1, -1)):
            rl.draw_line_ex(rl.Vector2(cx0, cy0), rl.Vector2(cx0 + dx * cl, cy0), 2.0, bd)
            rl.draw_line_ex(rl.Vector2(cx0, cy0), rl.Vector2(cx0, cy0 + dy * cl), 2.0, bd)
    elif mode == "minimal":
        rl.draw_rectangle(x, y, w, h, bg)
        rl.draw_rectangle(x, y + h - 2, w, 2, _scale_a(ac, 0.65))
    elif mode == "classic_gta":
        rl.draw_rectangle(x + 3, y + 3, w, h, sh)
        rl.draw_rectangle(x, y, w, h, bg)
        rl.draw_rectangle_lines_ex(rl.Rectangle(x, y, w, h), 2.5, bd)
    elif mode == "phone":
        r = min(0.48, max(0.28, round_))
        rl.draw_rectangle_rounded(rl.Rectangle(x + 2, y + 4, w, h), r, 10, sh)
        rl.draw_rectangle_rounded(rl.Rectangle(x, y, w, h), r, 10, bg)
        rl.draw_rectangle_rounded_lines_ex(rl.Rectangle(x, y, w, h), r, 10, 1.2, bd)
    elif mode == "sports":
        rl.draw_rectangle_rounded(rl.Rectangle(x + 2, y + 3, w, h), 0.18, 6, sh)
        rl.draw_rectangle_rounded(rl.Rectangle(x, y, w, h), 0.18, 6, bg)
        rl.draw_rectangle(x + 4, y, w - 8, 3, ac)
        rl.draw_rectangle_rounded_lines_ex(rl.Rectangle(x, y, w, h), 0.18, 6, 1.2, _scale_a(bd, 0.7))
    else:
        rl.draw_rectangle_rounded(rl.Rectangle(x, y, w, h), round_, 8, bg)
        rl.draw_rectangle_rounded_lines_ex(rl.Rectangle(x, y, w, h), round_, 8, 1.0, bd)


def top_button(label, x, y, h=34, size=18, min_w=96):
    """Auto-sized top HUD button matching the active HUD style. Text never escapes."""
    m = font.pointer()
    w = font.button_width(label, size, min_w=min_w, pad=30)
    x, y, w, h = int(x), int(y), int(w), int(h)
    on = x <= m.x < x + w and y <= m.y < y + h
    st = _cur
    if on:
        bg = st["accent"]
        fg = _c(16, 14, 20, 255) if (st["accent"].r * 0.299 + st["accent"].g * 0.587 + st["accent"].b * 0.114) > 150 else rl.WHITE
        bd = st["text"]
    else:
        bg = st["bg"]
        fg = st["text"]
        bd = st["border"]

    mode = st["mode"]
    if mode in ("comic", "arcade"):
        skew_rect(x + 3, y + 3, w, h, -6, st["shadow"])
        skew_rect(x, y, w, h, -6, bg)
        skew_lines(x, y, w, h, -6, st["accent"] if on else bd, 2.0)
    elif mode == "cyber":
        chamfer_panel(x, y, w, h, 7, bg=bg, border=st["accent"] if on else bd)
    elif mode == "tactical":
        rl.draw_rectangle(x, y, w, h, bg)
        for cx0, cy0, dx, dy in ((x, y, 1, 1), (x + w, y, -1, 1), (x, y + h, 1, -1), (x + w, y + h, -1, -1)):
            rl.draw_line_ex(rl.Vector2(cx0, cy0), rl.Vector2(cx0 + dx * 8, cy0), 2.0, st["accent"] if on else bd)
            rl.draw_line_ex(rl.Vector2(cx0, cy0), rl.Vector2(cx0, cy0 + dy * 8), 2.0, st["accent"] if on else bd)
    elif mode == "phone":
        rl.draw_rectangle_rounded(rl.Rectangle(x + 1, y + 3, w, h), 0.5, 10, st["shadow"])
        rl.draw_rectangle_rounded(rl.Rectangle(x, y, w, h), 0.5, 10, bg)
        rl.draw_rectangle_rounded_lines_ex(rl.Rectangle(x, y, w, h), 0.5, 10, 1.2, bd)
    elif mode == "minimal":
        rl.draw_rectangle(x, y, w, h, bg)
        rl.draw_rectangle(x, y + h - 2, w, 2, st["accent"] if on else bd)
    else:
        rl.draw_rectangle_rounded(rl.Rectangle(x, y, w, h), 0.25, 6, bg)
        rl.draw_rectangle_rounded_lines_ex(rl.Rectangle(x, y, w, h), 0.25, 6, 1.5 if on else 1.0, st["accent"] if on else bd)
        if not on:
            rl.draw_rectangle(x + 6, y + 8, 3, h - 16, st["accent"])

    avail = max(20, w - 20)
    sz = int(size)
    while sz > 12 and font.measure_text(label, sz, True) > avail:
        sz -= 1
    shown = font.fit(label, sz, avail, True)
    tw = font.measure_text(shown, sz, True)
    tx = int(x + (w - tw) / 2)
    font.draw_text(shown, tx, int(y + (h - sz) / 2 - 1), sz, fg, bold=True)
    return (on and font.clicked()), w


def radial_speedo(cx, cy, r, kmh, max_kmh, hp, fuel_f, car_name=""):
    """Analog 240° sports tachometer/speedometer dial with ticks, redline, sweeping needle & curved health/fuel arcs."""
    st = _cur
    cx, cy, r = float(cx), float(cy), float(r)
    rl.draw_circle(int(cx), int(cy + 4), r + 6, st["shadow"])
    rl.draw_circle(int(cx), int(cy), r + 2, st["bg"])
    rl.draw_ring(rl.Vector2(cx, cy), r - 2, r + 2, 0, 360, 36, st["border"])

    # 240° sweep from 150° to 390° (bottom-left to bottom-right)
    start_deg, span_deg = 150.0, 240.0
    frac = max(0.0, min(1.0, kmh / max(1.0, float(max_kmh))))
    # Track arc + redline zone
    rl.draw_ring(rl.Vector2(cx, cy), r - 14, r - 6, start_deg, start_deg + span_deg, 32, st["track"])
    rl.draw_ring(rl.Vector2(cx, cy), r - 14, r - 6, start_deg + span_deg * 0.78, start_deg + span_deg, 10, _c(245, 56, 56, 150))
    if frac > 0.01:
        rl.draw_ring(rl.Vector2(cx, cy), r - 14, r - 6, start_deg, start_deg + span_deg * frac, 28, st["accent"])

    # Tick marks
    for i in range(9):
        a = math.radians(start_deg + span_deg * (i / 8.0))
        c0, s0 = math.cos(a), math.sin(a)
        p0 = rl.Vector2(cx + c0 * (r - 18), cy + s0 * (r - 18))
        p1 = rl.Vector2(cx + c0 * (r - 5), cy + s0 * (r - 5))
        rl.draw_line_ex(p0, p1, 2.0 if i % 2 == 0 else 1.2, st["accent"] if i >= 7 else st["text"])

    # Sweeping needle
    na = math.radians(start_deg + span_deg * frac)
    tip = rl.Vector2(cx + math.cos(na) * (r - 16), cy + math.sin(na) * (r - 16))
    tail = rl.Vector2(cx - math.cos(na) * (r * 0.22), cy - math.sin(na) * (r * 0.22))
    rl.draw_line_ex(tail, tip, 3.0, st["accent"])
    rl.draw_circle(int(cx), int(cy), 6, st["accent2"])

    # Digital center readout
    ks = str(int(kmh))
    sz = max(20, int(r * 0.46))
    num(ks, int(cx - num_w(ks, sz) / 2), int(cy + r * 0.14), sz, st["text"])
    font.draw_text("км/ч", int(cx - font.measure_text("км/ч", 12, True) / 2), int(cy + r * 0.14 + sz - 2), 12, st["dim"], True)

    # Bottom twin micro-bars (health left, fuel right) inside lower dial
    bw = int(r * 0.72)
    thin_bar(int(cx - r * 0.85), int(cy + r + 8), bw, 6, hp, health_col(hp))
    thin_bar(int(cx + r * 0.13), int(cy + r + 8), bw, 6, fuel_f, RED if fuel_f < 0.15 else st["accent2"])
    if car_name:
        cn = font.fit(car_name, 13, int(r * 2.0))
        font.draw_text(cn, int(cx - font.measure_text(cn, 13) / 2), int(cy + r + 18), 13, st["text"])


def compass_tape(cx, y, w, h, heading_rad):
    """Live rotating tactical compass tape (С / СИ / И / ЈИ / Ј / ЈЗ / З / СЗ) along top center."""
    st = _cur
    x = int(cx - w // 2)
    rl.draw_rectangle(x, y, w, h, st["bg"])
    rl.draw_line(x, y + h, x + w, y + h, st["border"])
    rl.draw_triangle(rl.Vector2(cx, y + h), rl.Vector2(cx - 5, y + h + 7), rl.Vector2(cx + 5, y + h + 7), st["accent2"])
    deg = (math.degrees(heading_rad) + 90.0) % 360.0
    dirs = ((0, "С"), (45, "СИ"), (90, "И"), (135, "ЈИ"), (180, "Ј"), (225, "ЈЗ"), (270, "З"), (315, "СЗ"))
    rl.begin_scissor_mode(x + 4, y, w - 8, h)
    px_per_deg = w / 150.0
    for d0, lbl in dirs:
        diff = ((d0 - deg + 540.0) % 360.0) - 180.0
        px = cx + diff * px_per_deg
        if x - 20 < px < x + w + 20:
            major = (d0 % 90 == 0)
            rl.draw_line(int(px), y + h - (9 if major else 5), int(px), y + h, st["accent"] if major else st["dim"])
            tw = font.measure_text(lbl, 14 if major else 12, True)
            font.draw_text(lbl, int(px - tw / 2), y + 4, 14 if major else 12, st["accent2"] if lbl == "С" else st["text"], True)
    rl.end_scissor_mode()


def v_bar(x, y, w, h, f, col):
    """Vertical segmented telemetry bar (for Tactical HUD)."""
    f = max(0.0, min(1.0, f))
    n = 12
    gap = 2
    ch = (h - gap * (n - 1)) / n
    lit = int(round(f * n))
    for i in range(n):
        cy = int(y + h - (i + 1) * ch - i * gap)
        rl.draw_rectangle(int(x), cy, int(w), max(1, int(ch)), col if i < lit else TRACK)


def chevron_bar(x, y, w, h, f, col, n=12):
    """Slanted parallelogram boost/vital cells (for Arcade HUD)."""
    f = max(0.0, min(1.0, f))
    gap = 3
    cw = (w - gap * (n - 1)) / n
    full = f * n
    for i in range(n):
        cx = x + i * (cw + gap)
        c = col if i + 1 <= full + 1e-6 else (_c(col.r, col.g, col.b, 140) if i < full else TRACK)
        skew_rect(cx, y, max(2, cw), h, -5, c)


def minimap_frame(mcx, mcy, mr):
    """Draw the circular minimap outer ring matching the active HUD style."""
    st = _cur
    mode = st["mode"]
    rl.draw_circle(int(mcx), int(mcy + 3), mr + 5, st["shadow"])
    if mode == "sports":
        rl.draw_ring(rl.Vector2(mcx, mcy), mr - 1, mr + 4, 0, 360, 28, _c(16, 18, 24, 255))
        rl.draw_ring(rl.Vector2(mcx, mcy), mr + 2, mr + 4.5, 0, 360, 28, st["accent"])
    elif mode == "arcade":
        rl.draw_ring(rl.Vector2(mcx, mcy), mr - 1, mr + 4, 0, 360, 28, st["border"])
        rl.draw_ring(rl.Vector2(mcx, mcy), mr + 3.5, mr + 5.5, 0, 360, 28, st["accent2"])
    elif mode == "minimal":
        rl.draw_ring(rl.Vector2(mcx, mcy), mr, mr + 1.8, 0, 360, 28, _c(255, 255, 255, 165))
    else:
        rl.draw_ring(rl.Vector2(mcx, mcy), mr - 1, mr + 3, 0, 360, 24, _c(14, 16, 22, 255))
        rl.draw_ring(rl.Vector2(mcx, mcy), mr + 2, mr + 3.4, 0, 360, 24, st["border"])


def minimap_box_frame(mx, my, ms, shape):
    """Draw the frame for square / rounded_sq / chamfered minimaps."""
    st = _cur
    mode = st["mode"]
    if shape == "chamfer":
        c = 14
        pts = [
            (mx + c, my), (mx + ms - c, my), (mx + ms, my + c), (mx + ms, my + ms - c),
            (mx + ms - c, my + ms), (mx + c, my + ms), (mx, my + ms - c), (mx, my + c),
        ]
        for i in range(len(pts)):
            rl.draw_line_ex(rl.Vector2(*pts[i]), rl.Vector2(*pts[(i + 1) % len(pts)]), 2.5, st["border"])
        rl.draw_line_ex(rl.Vector2(mx + c, my + 2), rl.Vector2(mx + ms * 0.45, my + 2), 3.0, st["accent"])
    elif shape == "rounded_sq":
        rl.draw_rectangle_rounded_lines_ex(rl.Rectangle(mx - 2, my - 2, ms + 4, ms + 4), 0.14, 10, 3.0, st["bg"])
        rl.draw_rectangle_rounded_lines_ex(rl.Rectangle(mx - 3, my - 3, ms + 6, ms + 6), 0.14, 10, 1.5, st["border"])
    elif mode == "tactical":
        cl = 18
        for cx0, cy0, dx, dy in ((mx, my, 1, 1), (mx + ms, my, -1, 1), (mx, my + ms, 1, -1), (mx + ms, my + ms, -1, -1)):
            rl.draw_line_ex(rl.Vector2(cx0, cy0), rl.Vector2(cx0 + dx * cl, cy0), 2.5, st["accent"])
            rl.draw_line_ex(rl.Vector2(cx0, cy0), rl.Vector2(cx0, cy0 + dy * cl), 2.5, st["accent"])
        rl.draw_line(int(mx + ms // 2), int(my), int(mx + ms // 2), int(my + ms), _scale_a(st["border"], 0.25))
        rl.draw_line(int(mx), int(my + ms // 2), int(mx + ms), int(my + ms // 2), _scale_a(st["border"], 0.25))
    elif mode == "comic":
        rl.draw_rectangle_lines_ex(rl.Rectangle(mx - 3, my - 3, ms + 6, ms + 6), 4.0, st["border"])
        rl.draw_rectangle(int(mx - 3), int(my - 7), int(ms + 6), 5, st["accent"])
    elif mode == "retro":
        rl.draw_rectangle_lines_ex(rl.Rectangle(mx - 3, my - 3, ms + 6, ms + 6), 3.0, st["border"])
        rl.draw_rectangle_lines_ex(rl.Rectangle(mx, my, ms, ms), 1.5, st["accent"])
    else:
        rl.draw_rectangle_lines_ex(rl.Rectangle(mx - 3, my - 3, ms + 6, ms + 6), 3.5, st["border"])


def text(s, x, y, size, col, bold=False):
    if not _cur["light"]:
        font.draw_text(s, x + 1, y + 2, size, _c(0, 0, 0, int(col.a * 0.6)), bold)
    font.draw_text(s, x, y, size, col, bold)


def num(s, x, y, size, col):
    if not _cur["light"]:
        font.draw_text(s, x + 1, y + 2, size, _c(0, 0, 0, int(col.a * 0.6)), "cond")
    font.draw_text(s, x, y, size, col, "cond")


def num_w(s, size):
    return font.measure_text(s, size, "cond")


def seg_bar(x, y, w, h, f, col, n=20):
    f = max(0.0, min(1.0, f))
    mode = _cur["mode"]
    if mode == "arcade":
        chevron_bar(x, y, w, h, f, col, min(n, 14))
        return
    gap = 3 if mode in ("retro", "tactical") else 2
    cw = (w - gap * (n - 1)) / n
    full = f * n
    for i in range(n):
        cx = int(x + i * (cw + gap))
        c = col if i + 1 <= full + 1e-6 else (_c(col.r, col.g, col.b, 150) if i < full else TRACK)
        rl.draw_rectangle(cx, y, max(1, int(cw)), h, c)
    if mode in ("comic", "classic_gta"):
        rl.draw_rectangle_lines(int(x) - 1, int(y) - 1, int(w) + 2, int(h) + 2, _cur["border"])


def thin_bar(x, y, w, h, f, col):
    rnd = 0.0 if _cur["mode"] in ("retro", "tactical", "comic", "classic_gta", "cyber") else 1.0
    if rnd > 0.0:
        rl.draw_rectangle_rounded(rl.Rectangle(x, y, w, h), rnd, 4, TRACK)
        fw = int(w * max(0.0, min(1.0, f)))
        if fw > 1:
            rl.draw_rectangle_rounded(rl.Rectangle(x, y, max(fw, h), h), rnd, 4, col)
    else:
        rl.draw_rectangle(int(x), int(y), int(w), int(h), TRACK)
        fw = int(w * max(0.0, min(1.0, f)))
        if fw > 0:
            rl.draw_rectangle(int(x), int(y), fw, int(h), col)


def health_col(f):
    if _cur["light"]:
        return _c(min(220, int(210 * (1 - f) + 20)), min(170, int(155 * f + 25)), 40, 255)
    return _c(min(255, int(235 * (1 - f) + 40)), min(255, int(215 * f + 40)), 70, 255)


def heart(cx, cy, r, col):
    rl.draw_circle(int(cx - r * 0.5), int(cy - r * 0.25), r * 0.55, col)
    rl.draw_circle(int(cx + r * 0.5), int(cy - r * 0.25), r * 0.55, col)
    a, b, c = rl.Vector2(cx - r * 1.02, cy), rl.Vector2(cx, cy + r * 1.05), rl.Vector2(cx + r * 1.02, cy)
    rl.draw_triangle(a, b, c, col)
    rl.draw_triangle(a, c, b, col)


def coin(cx, cy, r, col=None):
    col = GOLD if col is None else col
    rl.draw_circle(int(cx), int(cy), r, col)
    rl.draw_ring(rl.Vector2(cx, cy), r * 0.62, r * 0.78, 0, 360, 20, _c(150, 100, 10, 200))


def fuel(cx, cy, r, col):
    rl.draw_rectangle(int(cx - r * 0.7), int(cy - r), int(r * 1.1), int(r * 2), col)
    rl.draw_rectangle(int(cx - r * 0.45), int(cy - r * 0.7), int(r * 0.6), int(r * 0.6), _c(0, 0, 0, 150))
    rl.draw_rectangle(int(cx + r * 0.45), int(cy - r * 0.2), int(r * 0.25), int(r * 1.2), col)


def keycap(label, x, y, size=16):
    w = max(size + 10, font.measure_text(label, size, True) + 14)
    rl.draw_rectangle_rounded(rl.Rectangle(x, y + 2, w, size + 8), 0.3, 6, _c(0, 0, 0, 120))
    rl.draw_rectangle_rounded(rl.Rectangle(x, y, w, size + 8), 0.3, 6, _c(236, 236, 232, 255))
    font.draw_text(label, int(x + (w - font.measure_text(label, size, True)) / 2), y + 3, size, _c(30, 30, 36, 255), True)
    return w


def draw_mini_preview(x, y, w, h, style_idx, show_fps=True):
    """Draw a faithful scaled preview of each of the 10 distinct HUD layouts over the 3D stage."""
    prev_idx = _cur_idx
    set_style(style_idx)
    try:
        st = _cur
        mode = st["mode"]

        def _mini_map(mx, my, ms, shape):
            if shape == "circle":
                r = ms / 2.0
                mcx, mcy = mx + r, my + r
                rl.draw_circle(int(mcx), int(mcy), r, _c(48, 56, 62, 225))
                rl.draw_line(int(mcx - r + 5), int(mcy), int(mcx + r - 5), int(mcy), _c(165, 170, 178, 190))
                rl.draw_line(int(mcx), int(mcy - r + 5), int(mcx), int(mcy + r - 5), _c(165, 170, 178, 190))
                minimap_frame(mcx, mcy, r)
                rl.draw_circle(int(mcx), int(mcy), 3.5, RED)
            else:
                rl.draw_rectangle(int(mx), int(my), int(ms), int(ms), _c(46, 54, 60, 225))
                rl.draw_line(int(mx + 4), int(my + ms // 2), int(mx + ms - 4), int(my + ms // 2), _c(165, 170, 178, 190))
                rl.draw_line(int(mx + ms // 2), int(my + 4), int(mx + ms // 2), int(my + ms - 4), _c(165, 170, 178, 190))
                minimap_box_frame(mx, my, ms, shape)
                rl.draw_circle(int(mx + ms // 2), int(my + ms // 2), 3.5, RED)

        ms = min(74, max(54, int(h * 0.27)))

        if mode == "sports":
            # Top-center telemetry bar + BL circular map + BR analog needle dial!
            tw = min(w - 24, 270)
            tx = x + (w - tw) // 2
            panel(tx, y + 6, tw, 30, 0.95)
            num("45 200 д.", tx + 10, y + 11, 18, GREEN)
            num("17:30", tx + tw - 54, y + 11, 18, TEXT)
            _mini_map(x + 12, y + h - ms - 12, ms, "circle")
            radial_speedo(x + w - 58, y + h - 66, 42, 84, 180, 0.82, 0.65)
        elif mode == "cyber":
            # TL chamfered map + TR chamfered cash + Bottom-center cockpit wing bar!
            _mini_map(x + 10, y + 8, ms, "chamfer")
            chamfer_panel(x + w - 146, y + 8, 136, 42, 8)
            num("45 200 д.", x + w - 134, y + 15, 19, st["accent2"])
            cw = min(w - 30, 280)
            cx = x + (w - cw) // 2
            cy = y + h - 54
            chamfer_panel(cx, cy, cw, 44, 10)
            seg_bar(cx + 12, cy + 18, cw // 3 - 14, 9, 0.82, health_col(0.82), 8)
            num("92", cx + cw // 2 - num_w("92", 30) // 2, cy + 5, 30, st["accent"])
            seg_bar(cx + cw - cw // 3 + 2, cy + 18, cw // 3 - 14, 9, 0.65, st["accent2"], 8)
        elif mode == "retro":
            # Full-width 80s Yugo dashboard binnacle across the bottom!
            dh = 68
            dy = y + h - dh - 4
            panel(x + 6, dy, w - 12, dh, 0.98)
            # Left amber LED bars
            font.draw_text("ЗДР", x + 16, dy + 10, 12, DIM, True)
            seg_bar(x + 48, dy + 12, 86, 10, 0.82, st["accent2"], 10)
            font.draw_text("ГОР", x + 16, dy + 34, 12, DIM, True)
            seg_bar(x + 48, dy + 36, 86, 10, 0.65, st["accent"], 10)
            # Center glowing speedometer + odometer cash
            num("74", x + w // 2 - 26, dy + 4, 38, st["accent"])
            font.draw_text("45 200 д.  17:30", x + w // 2 - 44, dy + 46, 13, TEXT, True)
            # Right recessed CRT square radar
            _mini_map(x + w - 66, dy + 6, 56, "square")
        elif mode == "tactical":
            # Top-center rotating compass tape + TL grid map + left vertical bars!
            compass_tape(x + w // 2, y + 6, min(220, w - 160), 26, 0.65)
            _mini_map(x + 10, y + 8, ms, "square")
            v_bar(x + 14, y + h - 76, 10, 64, 0.82, st["accent"])
            v_bar(x + 28, y + h - 76, 10, 64, 0.65, st["accent2"])
            num("68", x + 46, y + h - 64, 38, st["text"])
            num("45 200 д.", x + w - 98, y + 10, 18, st["accent"])
            font.draw_text("17:30", x + w - 54, y + 32, 14, st["dim"], True)
        elif mode == "minimal":
            # Pure floating typography, no heavy boxes!
            num("68", x + 16, y + h - 64, 44, TEXT)
            thin_bar(x + 16, y + h - 18, 96, 3, 0.82, st["accent2"])
            thin_bar(x + 16, y + h - 11, 96, 3, 0.65, TEXT)
            num("17:30", x + w - 62, y + 10, 22, TEXT)
            num("45 200 д.", x + w - 102, y + 36, 18, st["accent2"])
            _mini_map(x + w - ms - 12, y + h - ms - 12, ms, "circle")
        elif mode == "classic_gta":
            # Classic 2000s: Square BL map with integrated health & fuel bars underneath, big TR cash!
            mx, my = x + 12, y + h - ms - 26
            _mini_map(mx, my, ms, "square")
            thin_bar(mx, my + ms + 5, ms // 2 - 2, 7, 0.82, health_col(0.82))
            thin_bar(mx + ms // 2 + 2, my + ms + 5, ms // 2 - 2, 7, 0.65, st["accent2"])
            num("17:30", x + w - 68, y + 8, 24, TEXT)
            num("45 200 д.", x + w - 128, y + 34, 28, st["accent"])
            num("68 км/ч", x + w - 96, y + h - 38, 24, st["accent2"])
        elif mode == "arcade":
            # Arcade Racer: TL circular map + BR slanted RPM/chevron cluster!
            _mini_map(x + 10, y + 8, ms, "circle")
            panel(x + w - 144, y + 8, 134, 38, 0.94)
            num("45 200 д.", x + w - 134, y + 14, 19, st["accent"])
            panel(x + w - 178, y + h - 78, 166, 68, 0.95)
            num("112", x + w - 164, y + h - 76, 40, st["accent"])
            font.draw_text("км/ч", x + w - 94, y + h - 54, 13, st["accent2"], True)
            chevron_bar(x + w - 166, y + h - 30, 142, 8, 0.82, health_col(0.82), 10)
            chevron_bar(x + w - 166, y + h - 19, 142, 6, 0.65, st["accent2"], 10)
        elif mode == "phone":
            # Smartphone OS: TL Dynamic Island status pill + BR rounded-square GPS card + BL pill vitals!
            panel(x + 10, y + 8, 186, 30, 0.96, 0.5)
            font.draw_text("17:30", x + 22, y + 15, 14, TEXT, True)
            font.draw_text("45 200 д.", x + 76, y + 15, 14, st["accent2"], True)
            if show_fps:
                font.draw_text("60", x + 162, y + 15, 14, st["accent"], True)
            panel(x + 10, y + h - 68, 148, 58, 0.96, 0.35)
            num("68", x + 22, y + h - 66, 34, st["accent"])
            font.draw_text("км/ч", x + 64, y + h - 46, 12, DIM, True)
            thin_bar(x + 22, y + h - 24, 124, 5, 0.82, st["accent2"])
            thin_bar(x + 22, y + h - 16, 124, 4, 0.65, st["accent"])
            _mini_map(x + w - ms - 12, y + h - ms - 12, ms, "rounded_sq")
        else:
            # Classic Glass (0) & Comic Pop (3)
            cw = min(156, max(120, int(w * 0.30)))
            cx, cy = x + w - cw - 10, y + 10
            panel(cx, cy, cw, 52, 0.96, 0.22)
            coin(cx + 16, cy + 18, 7, st["accent"])
            num("45 200 д.", cx + 28, cy + 8, 20, GREEN)
            num("17:30", cx + cw - 10 - num_w("17:30", 18), cy + 9, 18, TEXT)
            thin_bar(cx + 10, cy + 40, cw - 20, 4, 0.42, st["accent"])
            vw, vh = min(170, max(136, int(w * 0.33))), 78
            vx, vy = x + 12, y + h - vh - 10
            panel(vx, vy, vw, vh, 0.96, 0.22)
            num("68", vx + 14, vy + 4, 36, st["accent"])
            font.draw_text("км/ч", vx + 18 + num_w("68", 36), vy + 22, 12, DIM, True)
            seg_bar(vx + 14, vy + 50, vw - 28, 8, 0.82, health_col(0.82), 12)
            thin_bar(vx + 14, vy + 64, vw - 28, 4, 0.65, st["accent"])
            _mini_map(x + w - ms - 12, y + h - ms - 12, ms, st["map_shape"])
    finally:
        set_style(prev_idx)
