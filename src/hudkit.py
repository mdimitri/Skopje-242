"""Shared look of the in-game HUD: one dark-glass panel style, segmented bars, tiny icons, key caps.

Everything is flat rectangles / circles / triangles (no textures, no per-frame allocations beyond a few Colors), so the
whole HUD stays a few dozen draw calls. Colours live here so every part of the HUD agrees.
"""
import pyray as rl

import font

INK = rl.Color(12, 14, 20, 178)               # panel glass
INK_HI = rl.Color(255, 255, 255, 26)          # 1 px top highlight / outline
TEXT = rl.Color(244, 244, 240, 255)
DIM = rl.Color(188, 192, 204, 210)
GOLD = rl.Color(255, 205, 64, 255)
GREEN = rl.Color(120, 224, 138, 255)
RED = rl.Color(244, 84, 70, 255)
BLUE = rl.Color(110, 170, 255, 255)
TRACK = rl.Color(255, 255, 255, 34)


def panel(x, y, w, h, a=1.0, round_=0.22):
    rl.draw_rectangle_rounded(rl.Rectangle(x, y, w, h), round_, 8, rl.Color(INK.r, INK.g, INK.b, int(INK.a * a)))
    rl.draw_rectangle_rounded_lines_ex(rl.Rectangle(x, y, w, h), round_, 8, 1.0, rl.Color(255, 255, 255, int(26 * a)))


def text(s, x, y, size, col, bold=False):
    """Text with a soft one-pixel drop shadow (readable on any ground, cheaper than the old 5-pass outline)."""
    font.draw_text(s, x + 1, y + 2, size, rl.Color(0, 0, 0, int(col.a * 0.6)), bold)
    font.draw_text(s, x, y, size, col, bold)


def num(s, x, y, size, col):
    """Big figures: the condensed caps face."""
    font.draw_text(s, x + 1, y + 2, size, rl.Color(0, 0, 0, int(col.a * 0.6)), "cond")
    font.draw_text(s, x, y, size, col, "cond")


def num_w(s, size):
    return font.measure_text(s, size, "cond")


def seg_bar(x, y, w, h, f, col, n=20):
    """n little cells with gaps; filled cells in col, the rest a faint track."""
    f = max(0.0, min(1.0, f))
    gap = 2
    cw = (w - gap * (n - 1)) / n
    full = f * n
    for i in range(n):
        cx = int(x + i * (cw + gap))
        c = col if i + 1 <= full + 1e-6 else (rl.Color(col.r, col.g, col.b, 150) if i < full else TRACK)
        rl.draw_rectangle(cx, y, max(1, int(cw)), h, c)


def thin_bar(x, y, w, h, f, col):
    rl.draw_rectangle_rounded(rl.Rectangle(x, y, w, h), 1.0, 4, TRACK)
    fw = int(w * max(0.0, min(1.0, f)))
    if fw > 1:
        rl.draw_rectangle_rounded(rl.Rectangle(x, y, max(fw, h), h), 1.0, 4, col)


def health_col(f):
    return rl.Color(min(255, int(235 * (1 - f) + 40)), min(255, int(215 * f + 40)), 70, 255)


# ---- icons (cx, cy = centre, r = half size)
def heart(cx, cy, r, col):
    rl.draw_circle(int(cx - r * 0.5), int(cy - r * 0.25), r * 0.55, col)
    rl.draw_circle(int(cx + r * 0.5), int(cy - r * 0.25), r * 0.55, col)
    a, b, c = rl.Vector2(cx - r * 1.02, cy), rl.Vector2(cx, cy + r * 1.05), rl.Vector2(cx + r * 1.02, cy)
    rl.draw_triangle(a, b, c, col)
    rl.draw_triangle(a, c, b, col)


def coin(cx, cy, r, col=GOLD):
    rl.draw_circle(int(cx), int(cy), r, col)
    rl.draw_ring(rl.Vector2(cx, cy), r * 0.62, r * 0.78, 0, 360, 20, rl.Color(150, 100, 10, 200))


def fuel(cx, cy, r, col):
    rl.draw_rectangle(int(cx - r * 0.7), int(cy - r), int(r * 1.1), int(r * 2), col)
    rl.draw_rectangle(int(cx - r * 0.45), int(cy - r * 0.7), int(r * 0.6), int(r * 0.6), rl.Color(0, 0, 0, 150))
    rl.draw_rectangle(int(cx + r * 0.45), int(cy - r * 0.2), int(r * 0.25), int(r * 1.2), col)


def keycap(label, x, y, size=16):
    """A little keyboard key; returns its width."""
    w = max(size + 10, font.measure_text(label, size, True) + 14)
    rl.draw_rectangle_rounded(rl.Rectangle(x, y + 2, w, size + 8), 0.3, 6, rl.Color(0, 0, 0, 120))
    rl.draw_rectangle_rounded(rl.Rectangle(x, y, w, size + 8), 0.3, 6, rl.Color(236, 236, 232, 255))
    font.draw_text(label, int(x + (w - font.measure_text(label, size, True)) / 2), y + 3, size, rl.Color(30, 30, 36, 255), True)
    return w
