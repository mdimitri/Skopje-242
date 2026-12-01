"""Lettering on service vehicles: Cyrillic words from the game's font, laid on both sides of the body so that they follow its
curves.  Pure numpy + PIL; gl3d adds the triangles to the vehicle's arrays.
"""
import os
from functools import lru_cache

import numpy as np
from PIL import Image, ImageDraw, ImageFont

FONT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "fonts", "Oswald-SemiBold.ttf")
BLUE, WHITE, RED = (28, 58, 160), (246, 246, 250), (196, 24, 30)

# vehicle name -> (word, centre x, centre y, letter height, widest, colour); metres in the car's frame
SIGNS = {
    "Policiska Skoda": ("ПОЛИЦИЈА", -0.22, 0.68, 0.19, 1.50, BLUE),
    "Maritsa": ("ПОЛИЦИЈА", -0.15, 0.90, 0.27, 2.30, WHITE),
    "Helikopter Policija": ("ПОЛИЦИЈА", -0.30, 0.87, 0.22, 1.50, WHITE),
    "Brza Pomosh": ("БРЗА ПОМОШ", -0.85, 1.55, 0.27, 2.30, RED),
    "Pozharna": ("ПОЖАРНА", -1.15, 2.815, 0.26, 2.60, WHITE),
}
ROWS = 36                     # raster rows over the height of a capital letter
PIECE = 0.05                  # longest unbroken stretch of a row (m): short enough to follow a curved panel
LIFT = 0.012                  # how far the letters stand off the body (m)


@lru_cache(maxsize=None)
def _runs(word):
    """([(row, first column, past last column)], columns) of the word's capitals, ROWS rows high; row 0 is the top."""
    font = ImageFont.truetype(FONT, 200)
    top, bottom = font.getbbox("П")[1], font.getbbox("П")[3]
    left, _, right, _ = font.getbbox(word)
    image = Image.new("L", (right - left, bottom - top))
    ImageDraw.Draw(image).text((-left, -top), word, font=font, fill=255)
    columns = max(1, round(image.width * ROWS / image.height))
    on = np.asarray(image.resize((columns, ROWS), Image.LANCZOS)) > 110
    runs = []
    for r in range(ROWS):
        edges = np.flatnonzero(np.diff(np.concatenate(([False], on[r], [False])).astype(np.int8)))
        runs += [(r, int(a), int(b)) for a, b in zip(edges[::2], edges[1::2])]
    return runs, columns


def _surface(body, x, y, side):
    """The outermost z (towards `side`) of the body triangles (T,3,3) at every (x, y); NaN where there is none."""
    t = body[(body[:, :, 2] * side).max(1) > 0]
    lo, hi = np.array((x.min(), y.min())), np.array((x.max(), y.max()))
    t = t[np.all((t[:, :, :2].max(1) >= lo) & (t[:, :, :2].min(1) <= hi), axis=1)]
    out = np.full(len(x), np.nan)
    if not len(t):
        return out
    a, b, c = t[:, 0], t[:, 1], t[:, 2]
    d = (b[:, 1] - c[:, 1]) * (a[:, 0] - c[:, 0]) + (c[:, 0] - b[:, 0]) * (a[:, 1] - c[:, 1])
    keep = np.abs(d) > 1e-9
    a, b, c, d = a[keep], b[keep], c[keep], d[keep]
    for start in range(0, len(x), 512):
        px, py = x[start:start + 512, None], y[start:start + 512, None]
        u = ((b[:, 1] - c[:, 1]) * (px - c[:, 0]) + (c[:, 0] - b[:, 0]) * (py - c[:, 1])) / d
        w = ((c[:, 1] - a[:, 1]) * (px - c[:, 0]) + (a[:, 0] - c[:, 0]) * (py - c[:, 1])) / d
        z = u * a[:, 2] + w * b[:, 2] + (1 - u - w) * c[:, 2]
        z = np.where((u >= -1e-6) & (w >= -1e-6) & (u + w <= 1 + 1e-6), z * side, -np.inf)
        best = z.max(1)
        out[start:start + 512] = np.where(np.isfinite(best), best * side, np.nan)
    return out


def sign(name, body):
    """(triangles (N,3,3), colour) of the lettering on both sides of a vehicle whose body is the triangle soup (M,3)."""
    word, cx, cy, height, widest, colour = SIGNS[name]
    runs, columns = _runs(word)
    cell_y = height / ROWS
    cell_x = min(cell_y, widest / columns)
    body = np.asarray(body, np.float64).reshape(-1, 3, 3)
    sides = []
    for side in (1, -1):
        quads = []
        for r, a, b in runs:
            u0, u1 = (a - columns / 2) * cell_x, (b - columns / 2) * cell_x
            v1 = cy + height / 2 - r * cell_y
            v0 = v1 - cell_y
            cuts = np.linspace(u0, u1, int(np.ceil((u1 - u0) / PIECE)) + 1)
            for p, q in zip(cuts, cuts[1:]):                 # u runs to the reader's right: +x on one side, -x on the other
                corners = ((p, v0), (q, v0), (q, v1), (p, v0), (q, v1), (p, v1))
                quads.append([(cx + side * u, v) for u, v in corners])
        xy = np.array(quads).reshape(-1, 2)
        z = _surface(body, xy[:, 0], xy[:, 1], side)
        z = np.where(np.isnan(z), np.nanmedian(z) if np.isfinite(z).any() else side * 1.0, z) + side * LIFT
        sides.append(np.column_stack((xy, z)).reshape(-1, 3, 3))
    return np.concatenate(sides).astype(np.float32), colour
