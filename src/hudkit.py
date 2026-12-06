"""Shared look of the in-game HUD with 10 distinct visual styles.

Everything is flat primitives (no textures, minimal draw calls) so the whole HUD
stays fast while offering 10 genuinely different aesthetics: geometry, borders,
accents, bars, minimap rings, top buttons, and typography palettes.
"""
import pyray as rl

import font


def _c(r, g, b, a=255):
    return rl.Color(int(r), int(g), int(b), int(a))


# Each HUD style defines:
#   name, desc, mode ('glass'|'comic'|'brutal'|'neon'|'retro'|'tactical'|'velvet'|'minimal'|'blueprint'|'paper'),
#   bg, border, accent, accent2, text, dim, track, shadow, light (bool)
STYLES = (
    {
        "name": "Темно стакло",
        "desc": "Класичен темен проѕирен панел со златни акценти",
        "mode": "glass",
        "bg": _c(12, 14, 20, 186),
        "border": _c(255, 255, 255, 34),
        "accent": _c(255, 205, 64, 255),
        "accent2": _c(120, 224, 138, 255),
        "text": _c(244, 244, 240, 255),
        "dim": _c(188, 192, 204, 215),
        "track": _c(255, 255, 255, 36),
        "shadow": _c(0, 0, 0, 110),
        "light": False,
    },
    {
        "name": "Стрип поп",
        "desc": "Смели стрип-картички со дебел црн раб, сенка и поп бои",
        "mode": "comic",
        "bg": _c(255, 248, 230, 242),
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
        "name": "Скопје 1963 (Брутализам)",
        "desc": "Остар архитектонски бетон со двоен раб и теракота акценти",
        "mode": "brutal",
        "bg": _c(46, 48, 50, 228),
        "border": _c(196, 190, 178, 195),
        "accent": _c(224, 92, 62, 255),
        "accent2": _c(236, 188, 92, 255),
        "text": _c(242, 238, 228, 255),
        "dim": _c(186, 182, 172, 220),
        "track": _c(242, 238, 228, 42),
        "shadow": _c(12, 12, 12, 170),
        "light": False,
    },
    {
        "name": "Неон Вардар",
        "desc": "Ноќен сајбер-неон со цијан и магента двојни рамки",
        "mode": "neon",
        "bg": _c(8, 12, 30, 210),
        "border": _c(0, 226, 255, 220),
        "accent": _c(255, 56, 152, 255),
        "accent2": _c(0, 232, 255, 255),
        "text": _c(232, 248, 255, 255),
        "dim": _c(134, 188, 220, 220),
        "track": _c(0, 226, 255, 40),
        "shadow": _c(255, 40, 140, 85),
        "light": False,
    },
    {
        "name": "Југо 80-ти (Ретро)",
        "desc": "Стара инструмент-табла со портокалово-килибарни LED сегменти",
        "mode": "retro",
        "bg": _c(24, 20, 16, 234),
        "border": _c(156, 134, 102, 200),
        "accent": _c(255, 146, 36, 255),
        "accent2": _c(255, 210, 74, 255),
        "text": _c(255, 220, 154, 255),
        "dim": _c(196, 156, 102, 220),
        "track": _c(255, 146, 36, 38),
        "shadow": _c(0, 0, 0, 175),
        "light": False,
    },
    {
        "name": "Тактички МВР",
        "desc": "Аголни нишански загради и фосфорно зелена телеметрија",
        "mode": "tactical",
        "bg": _c(14, 22, 18, 194),
        "border": _c(92, 236, 148, 215),
        "accent": _c(92, 236, 148, 255),
        "accent2": _c(255, 198, 62, 255),
        "text": _c(222, 252, 230, 255),
        "dim": _c(136, 198, 156, 215),
        "track": _c(92, 236, 148, 38),
        "shadow": _c(0, 0, 0, 115),
        "light": False,
    },
    {
        "name": "Злато и Кадифе",
        "desc": "Бордо луксузни панели со двојна златна рамка",
        "mode": "velvet",
        "bg": _c(36, 12, 20, 222),
        "border": _c(236, 194, 96, 220),
        "accent": _c(248, 204, 94, 255),
        "accent2": _c(255, 234, 170, 255),
        "text": _c(252, 242, 224, 255),
        "dim": _c(216, 180, 148, 215),
        "track": _c(236, 194, 96, 40),
        "shadow": _c(14, 4, 8, 170),
        "light": False,
    },
    {
        "name": "Минимал чист",
        "desc": "Ултра-чист без рамки со тенка линија и многу простор",
        "mode": "minimal",
        "bg": _c(14, 16, 22, 122),
        "border": _c(255, 255, 255, 24),
        "accent": _c(255, 255, 255, 245),
        "accent2": _c(124, 226, 178, 255),
        "text": _c(250, 250, 252, 255),
        "dim": _c(208, 212, 224, 215),
        "track": _c(255, 255, 255, 34),
        "shadow": _c(0, 0, 0, 50),
        "light": False,
    },
    {
        "name": "Технички план",
        "desc": "Инженерски сино-бел нацрт со тенка мрежа и координати",
        "mode": "blueprint",
        "bg": _c(12, 34, 68, 218),
        "border": _c(184, 222, 255, 210),
        "accent": _c(110, 226, 255, 255),
        "accent2": _c(255, 226, 104, 255),
        "text": _c(236, 246, 255, 255),
        "dim": _c(166, 206, 244, 220),
        "track": _c(184, 222, 255, 42),
        "shadow": _c(4, 12, 28, 150),
        "light": False,
    },
    {
        "name": "Дневен весник",
        "desc": "Светла слонова коска со црно мастило — лесна читливост на сонце",
        "mode": "paper",
        "bg": _c(246, 242, 232, 232),
        "border": _c(44, 40, 36, 215),
        "accent": _c(196, 38, 46, 255),
        "accent2": _c(36, 124, 72, 255),
        "text": _c(26, 24, 22, 255),
        "dim": _c(92, 86, 78, 230),
        "track": _c(40, 36, 32, 42),
        "shadow": _c(20, 18, 16, 95),
        "light": True,
    },
)

STYLE_NAMES = [s["name"] for s in STYLES]

# Module-level live palette globals (kept in sync by set_style so existing callers work seamlessly)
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
    GREEN = _c(28, 136, 70, 255) if _cur["light"] else _c(120, 224, 138, 255)


def get_style():
    return _cur


def style_index():
    return _cur_idx


def _scale_a(col, a):
    return _c(col.r, col.g, col.b, max(0, min(255, int(col.a * a))))


def panel(x, y, w, h, a=1.0, round_=0.22):
    """Draw a HUD panel according to the active HUD style."""
    x, y, w, h = int(x), int(y), int(w), int(h)
    st = _cur
    mode = st["mode"]
    bg = _scale_a(st["bg"], a)
    bd = _scale_a(st["border"], a)
    ac = _scale_a(st["accent"], a)
    sh = _scale_a(st["shadow"], a)

    if mode == "glass":
        rl.draw_rectangle_rounded(rl.Rectangle(x, y, w, h), round_, 8, bg)
        rl.draw_rectangle_rounded_lines_ex(rl.Rectangle(x, y, w, h), round_, 8, 1.0, bd)
    elif mode == "comic":
        rl.draw_rectangle(x + 5, y + 5, w, h, sh)
        rl.draw_rectangle(x, y, w, h, bg)
        rl.draw_rectangle(x, y, w, 4, ac)
        rl.draw_rectangle_lines_ex(rl.Rectangle(x, y, w, h), 3.0, bd)
    elif mode == "brutal":
        rl.draw_rectangle(x + 3, y + 3, w, h, sh)
        rl.draw_rectangle(x, y, w, h, bg)
        rl.draw_rectangle(x, y, 4, h, ac)
        rl.draw_rectangle_lines_ex(rl.Rectangle(x, y, w, h), 2.0, bd)
        if w > 30 and h > 24:
            rl.draw_rectangle_lines_ex(rl.Rectangle(x + 4, y + 4, w - 8, h - 8), 1.0, _scale_a(st["border"], a * 0.4))
    elif mode == "neon":
        rl.draw_rectangle(x - 1, y - 1, w + 2, h + 2, sh)
        rl.draw_rectangle_rounded(rl.Rectangle(x, y, w, h), min(0.16, round_), 6, bg)
        rl.draw_rectangle_rounded_lines_ex(rl.Rectangle(x, y, w, h), min(0.16, round_), 6, 1.5, bd)
        rl.draw_rectangle(x + 8, y, max(12, w // 3), 2, ac)
    elif mode == "retro":
        rl.draw_rectangle(x + 2, y + 2, w, h, sh)
        rl.draw_rectangle(x, y, w, h, bg)
        rl.draw_rectangle_lines_ex(rl.Rectangle(x, y, w, h), 2.0, bd)
        rl.draw_rectangle(x + 2, y + 2, w - 4, 2, _scale_a(st["accent"], a * 0.65))
        rl.draw_rectangle(x + 2, y + h - 4, w - 4, 2, _scale_a(st["accent2"], a * 0.35))
    elif mode == "tactical":
        rl.draw_rectangle(x, y, w, h, bg)
        cl = min(14, max(6, min(w, h) // 4))
        # Corner brackets
        for cx0, cy0, dx, dy in ((x, y, 1, 1), (x + w, y, -1, 1), (x, y + h, 1, -1), (x + w, y + h, -1, -1)):
            rl.draw_line_ex(rl.Vector2(cx0, cy0), rl.Vector2(cx0 + dx * cl, cy0), 2.0, bd)
            rl.draw_line_ex(rl.Vector2(cx0, cy0), rl.Vector2(cx0, cy0 + dy * cl), 2.0, bd)
    elif mode == "velvet":
        rl.draw_rectangle(x + 3, y + 3, w, h, sh)
        rl.draw_rectangle_rounded(rl.Rectangle(x, y, w, h), min(0.14, round_), 6, bg)
        rl.draw_rectangle_rounded_lines_ex(rl.Rectangle(x, y, w, h), min(0.14, round_), 6, 1.5, bd)
        if w > 28 and h > 24:
            rl.draw_rectangle_lines_ex(rl.Rectangle(x + 4, y + 4, w - 8, h - 8), 1.0, _scale_a(st["accent2"], a * 0.45))
    elif mode == "minimal":
        rl.draw_rectangle(x, y, w, h, bg)
        rl.draw_rectangle(x, y + h - 2, w, 2, _scale_a(st["accent"], a * 0.7))
    elif mode == "blueprint":
        rl.draw_rectangle(x, y, w, h, bg)
        grid_c = _scale_a(st["border"], a * 0.14)
        for gx in range(x + 16, x + w, 16):
            rl.draw_line(gx, y + 1, gx, y + h - 1, grid_c)
        for gy in range(y + 16, y + h, 16):
            rl.draw_line(x + 1, gy, x + w - 1, gy, grid_c)
        rl.draw_rectangle_lines_ex(rl.Rectangle(x, y, w, h), 1.5, bd)
        rl.draw_rectangle(x, y, 6, 6, ac)
    elif mode == "paper":
        rl.draw_rectangle(x + 3, y + 3, w, h, sh)
        rl.draw_rectangle(x, y, w, h, bg)
        rl.draw_rectangle(x, y, w, 3, ac)
        rl.draw_rectangle_lines_ex(rl.Rectangle(x, y, w, h), 1.5, bd)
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

    if st["mode"] in ("comic", "brutal", "retro", "blueprint", "paper"):
        rl.draw_rectangle(x + 3, y + 3, w, h, st["shadow"])
        rl.draw_rectangle(x, y, w, h, bg)
        rl.draw_rectangle_lines_ex(rl.Rectangle(x, y, w, h), 2.0 if st["mode"] == "comic" else 1.5, bd)
        if not on:
            rl.draw_rectangle(x + 5, y + 7, 3, h - 14, st["accent"])
    elif st["mode"] == "tactical":
        rl.draw_rectangle(x, y, w, h, bg)
        cl = 8
        for cx0, cy0, dx, dy in ((x, y, 1, 1), (x + w, y, -1, 1), (x, y + h, 1, -1), (x + w, y + h, -1, -1)):
            rl.draw_line_ex(rl.Vector2(cx0, cy0), rl.Vector2(cx0 + dx * cl, cy0), 2.0, st["accent"] if on else bd)
            rl.draw_line_ex(rl.Vector2(cx0, cy0), rl.Vector2(cx0, cy0 + dy * cl), 2.0, st["accent"] if on else bd)
    elif st["mode"] == "minimal":
        rl.draw_rectangle(x, y, w, h, bg)
        rl.draw_rectangle(x, y + h - 2, w, 2, st["accent"] if on else bd)
    else:
        rl.draw_rectangle_rounded(rl.Rectangle(x, y, w, h), 0.28, 6, bg)
        rl.draw_rectangle_rounded_lines_ex(rl.Rectangle(x, y, w, h), 0.28, 6, 1.5 if on else 1.0, st["accent"] if on else bd)
        if not on:
            rl.draw_rectangle(x + 6, y + 8, 3, h - 16, st["accent"])

    avail = max(20, w - 20)
    sz = int(size)
    while sz > 12 and font.measure_text(label, sz, True) > avail:
        sz -= 1
    shown = font.fit(label, sz, avail, True)
    tw = font.measure_text(shown, sz, True)
    tx = int(x + (w - tw) / 2) if (on or st["mode"] in ("tactical", "minimal")) else int(x + 12 + (avail - tw) / 2)
    font.draw_text(shown, tx, int(y + (h - sz) / 2 - 1), sz, fg, bold=True)
    return (on and font.clicked()), w


def minimap_frame(mcx, mcy, mr):
    """Draw the minimap outer ring matching the active HUD style."""
    st = _cur
    mode = st["mode"]
    rl.draw_circle(int(mcx), int(mcy + 3), mr + 5, st["shadow"])
    if mode == "comic":
        rl.draw_ring(rl.Vector2(mcx, mcy), mr - 1, mr + 5, 0, 360, 28, st["border"])
        rl.draw_ring(rl.Vector2(mcx, mcy), mr + 4, mr + 6.5, 0, 360, 28, st["accent"])
    elif mode == "neon":
        rl.draw_ring(rl.Vector2(mcx, mcy), mr - 1, mr + 3.5, 0, 360, 28, st["border"])
        rl.draw_ring(rl.Vector2(mcx, mcy), mr + 3.5, mr + 5.5, 0, 360, 28, _c(st["accent"].r, st["accent"].g, st["accent"].b, 140))
    elif mode == "velvet":
        rl.draw_ring(rl.Vector2(mcx, mcy), mr - 1, mr + 4, 0, 360, 28, st["bg"])
        rl.draw_ring(rl.Vector2(mcx, mcy), mr + 2, mr + 4.5, 0, 360, 28, st["accent"])
    elif mode == "tactical":
        rl.draw_ring(rl.Vector2(mcx, mcy), mr - 1, mr + 2.5, 0, 360, 28, st["border"])
        for ang_deg in (0, 90, 180, 270):
            rl.draw_ring(rl.Vector2(mcx, mcy), mr + 3, mr + 5.5, ang_deg - 10, ang_deg + 10, 4, st["accent"])
    elif mode == "paper":
        rl.draw_ring(rl.Vector2(mcx, mcy), mr - 1, mr + 4, 0, 360, 28, st["bg"])
        rl.draw_ring(rl.Vector2(mcx, mcy), mr + 3, mr + 4.5, 0, 360, 28, st["border"])
    else:
        rl.draw_ring(rl.Vector2(mcx, mcy), mr - 1, mr + 3, 0, 360, 24, _c(14, 16, 22, 255))
        rl.draw_ring(rl.Vector2(mcx, mcy), mr + 2, mr + 3.4, 0, 360, 24, st["border"])


def text(s, x, y, size, col, bold=False):
    """Text with a soft drop shadow on dark styles (crisp ink on light styles)."""
    if not _cur["light"]:
        font.draw_text(s, x + 1, y + 2, size, _c(0, 0, 0, int(col.a * 0.6)), bold)
    font.draw_text(s, x, y, size, col, bold)


def num(s, x, y, size, col):
    """Big figures: the condensed caps face."""
    if not _cur["light"]:
        font.draw_text(s, x + 1, y + 2, size, _c(0, 0, 0, int(col.a * 0.6)), "cond")
    font.draw_text(s, x, y, size, col, "cond")


def num_w(s, size):
    return font.measure_text(s, size, "cond")


def seg_bar(x, y, w, h, f, col, n=20):
    """n little cells with gaps; filled cells in col, the rest a faint track."""
    f = max(0.0, min(1.0, f))
    mode = _cur["mode"]
    gap = 3 if mode in ("retro", "brutal", "tactical") else 2
    cw = (w - gap * (n - 1)) / n
    full = f * n
    for i in range(n):
        cx = int(x + i * (cw + gap))
        c = col if i + 1 <= full + 1e-6 else (_c(col.r, col.g, col.b, 150) if i < full else TRACK)
        rl.draw_rectangle(cx, y, max(1, int(cw)), h, c)
    if mode in ("comic", "paper"):
        rl.draw_rectangle_lines(int(x) - 1, int(y) - 1, int(w) + 2, int(h) + 2, _cur["border"])


def thin_bar(x, y, w, h, f, col):
    rnd = 0.0 if _cur["mode"] in ("brutal", "retro", "tactical", "blueprint", "comic") else 1.0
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


# ---- icons (cx, cy = centre, r = half size)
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
    """A little keyboard key; returns its width."""
    w = max(size + 10, font.measure_text(label, size, True) + 14)
    rl.draw_rectangle_rounded(rl.Rectangle(x, y + 2, w, size + 8), 0.3, 6, _c(0, 0, 0, 120))
    rl.draw_rectangle_rounded(rl.Rectangle(x, y, w, size + 8), 0.3, 6, _c(236, 236, 232, 255))
    font.draw_text(label, int(x + (w - font.measure_text(label, size, True)) / 2), y + 3, size, _c(30, 30, 36, 255), True)
    return w


def draw_mini_preview(x, y, w, h, style_idx, show_fps=True):
    """Draw a live scaled gameplay HUD preview inside a viewport rectangle (used by the settings menu)."""
    prev_idx = _cur_idx
    set_style(style_idx)
    try:
        st = _cur
        # Top-right wallet + clock card
        cw = min(156, max(120, int(w * 0.30)))
        cx = x + w - cw - 10
        cy = y + 10
        panel(cx, cy, cw, 54, 0.96, 0.22)
        coin(cx + 16, cy + 19, 7, st["accent"])
        num("45 200 д.", cx + 28, cy + 8, 20, GREEN)
        num("17:30", cx + cw - 10 - num_w("17:30", 18), cy + 9, 18, TEXT)
        thin_bar(cx + 10, cy + 42, cw - 20, 4, 0.42, st["accent"])

        # Top buttons (never overflowing!)
        b2_w = font.button_width("× Излез", 13, min_w=64, pad=18)
        b1_w = font.button_width("Мени (Esc)", 13, min_w=74, pad=18)
        b2_x = cx - b2_w - 8
        b1_x = b2_x - b1_w - 6
        if b1_x > x + 12:
            for bx, bw_i, blab in ((b1_x, b1_w, "Мени (Esc)"), (b2_x, b2_w, "× Излез")):
                panel(bx, cy, bw_i, 24, 0.94, 0.25)
                tw = font.measure_text(blab, 13, True)
                font.draw_text(blab, int(bx + (bw_i - tw) / 2), cy + 5, 13, TEXT, True)

        if show_fps:
            fps_s = "60 FPS"
            fw = font.measure_text(fps_s, 13, True) + 14
            fx = x + (w - fw) // 2
            panel(fx, cy, fw, 22, 0.85, 0.35)
            font.draw_text(fps_s, fx + 7, cy + 4, 13, st["accent2"], True)

        # Lower-left speed + health + fuel card
        vw = min(176, max(136, int(w * 0.34)))
        vh = 82
        vx, vy = x + 10, y + h - vh - 10
        panel(vx, vy, vw, vh, 0.96, 0.22)
        num("68", vx + 12, vy + 4, 38, st["accent"])
        font.draw_text("км/ч", vx + 16 + num_w("68", 38), vy + 24, 12, DIM, True)
        font.draw_text("Zastava Yugo", vx + 12, vy + 44, 12, TEXT)
        heart(vx + 18, vy + 63, 5, health_col(0.82))
        seg_bar(vx + 30, vy + 58, vw - 44, 8, 0.82, health_col(0.82), 12)
        fuel(vx + 18, vy + 74, 4, st["accent"])
        thin_bar(vx + 30, vy + 72, vw - 44, 4, 0.65, st["accent"])

        # Lower-right minimap ring preview
        mr = min(38, max(26, int(h * 0.14)))
        mcx, mcy = x + w - mr - 14, y + h - mr - 14
        rl.draw_circle(int(mcx), int(mcy), mr, _c(48, 56, 62, 220))
        rl.draw_line(int(mcx - mr + 6), int(mcy), int(mcx + mr - 6), int(mcy), _c(160, 165, 170, 180))
        rl.draw_line(int(mcx), int(mcy - mr + 6), int(mcx), int(mcy + mr - 6), _c(160, 165, 170, 180))
        minimap_frame(mcx, mcy, mr)
        rl.draw_circle(int(mcx), int(mcy), 4, RED)
    finally:
        set_style(prev_idx)
