"""Lettering on service vehicles: Cyrillic words from the game's font, laid on both sides of the body so that they follow its
curves.  Pure numpy + PIL; gl3d adds the triangles to the vehicle's arrays.
"""
import os
import random
from functools import lru_cache

import numpy as np
from PIL import Image, ImageDraw, ImageFont

import carsketch

FONT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "fonts", "Oswald-SemiBold.ttf")
BLUE, WHITE, RED = (28, 58, 160), (246, 246, 250), (196, 24, 30)

# vehicle name -> (word, centre x, centre y, letter height, widest, colour); metres in the car's frame
SIGNS = {
    "Pajak Vlechna Sluzhba": ("ПАЈАК СЛУЖБА", 2.735, 1.34, .165, 1.58, WHITE),
    "Policiska Skoda": ("ПОЛИЦИЈА", -0.22, 0.68, 0.19, 1.50, BLUE),
    "Maritsa": ("ПОЛИЦИЈА", -0.15, 0.90, 0.27, 2.30, WHITE),
    "Helikopter Policija": ("ПОЛИЦИЈА", -0.30, 0.87, 0.22, 1.50, WHITE),
    "Brza Pomosh": ("БРЗА ПОМОШ", -0.85, 1.55, 0.27, 2.30, RED),
    "Pozharna": ("ПОЖАРНА", -1.15, 2.815, 0.26, 2.60, WHITE),
}
# the same on the bodies of assets/cars from sketches (carsketch.py)
SKETCH_SIGNS = {
    "Policiska Skoda": ("ПОЛИЦИЈА", -0.22, 0.79, 0.17, 1.50, BLUE),
    "Pozharna": ("ПОЖАРНА", -1.66, 1.95, 0.42, 3.20, WHITE),
}
ROWS = 36                     # raster rows over the height of a capital letter
PIECE = 0.05                  # longest unbroken stretch of a row (m): short enough to follow a curved panel
LIFT = 0.012                  # how far the letters stand off the body (m)


@lru_cache(maxsize=2048)
def plate_number(kind, colour):
    """A deterministic Macedonian registration per vehicle model variation."""
    rng = random.Random((int(kind) + 1) * 104729 + int(colour) * 13007)
    city = "СК" if rng.random() < 0.5 else rng.choice(("КУ", "ТЕ", "ОХ", "БТ", "ПР", "ШТ", "ВЕ", "ГВ", "КИ", "КО", "РЕ", "СТ", "ДЕ", "КА", "НГ", "РА", "БР", "КР"))
    letters = "АБВГДЕЗИКМНОПРСТУХ"
    number = f"{rng.randint(100, 999):03d}"
    suffix = rng.choice(letters) + rng.choice(letters)
    return f"{city}-{number}-{suffix}"


def plate_mesh(kind, colour, length, width, y0, shift=0.0, rear_only=False, mounts=None):
    """Two small EU-style Macedonian plates and raised Cyrillic registration lettering."""
    code = plate_number(kind, colour)
    fallback_w, fallback_h = min(0.55, width * 0.42), 0.12
    pixels, colours = [], []

    def quad(x, y0_, y1_, z0, z1, normal, col, centre_z=0.0):
        # Mirror the full front layout so both faces read left to right from outside the car.
        z0, z1 = (2 * centre_z - z1, 2 * centre_z - z0) if normal > 0 else (z1, z0)
        points = ((x, y0_, z0), (x, y0_, z1), (x, y1_, z1), (x, y0_, z0), (x, y1_, z1), (x, y1_, z0))
        pixels.extend(points)
        colours.extend((col,) * 6)

    def text_runs(text, x, cy, maxw, ht, normal, col, centre_z, mirror_z=None):
        font = ImageFont.truetype(FONT, 180)
        box = font.getbbox(text)
        mask = Image.new("L", (box[2] - box[0], box[3] - box[1]))
        ImageDraw.Draw(mask).text((-box[0], -box[1]), text, font=font, fill=255)
        cols = max(1, min(96, round(mask.width * 12 / max(mask.height, 1))))
        rows = 12
        mask = mask.resize((cols, rows), Image.LANCZOS)
        on = np.asarray(mask) > 100
        dz, dy = maxw / cols, ht / rows
        mz = centre_z if mirror_z is None else mirror_z
        for r in range(rows):
            edges = np.flatnonzero(np.diff(np.concatenate(([False], on[r], [False])).astype(np.int8)))
            for a, b in zip(edges[::2], edges[1::2]):
                z0 = centre_z - maxw / 2 + int(a) * dz
                z1 = centre_z - maxw / 2 + int(b) * dz
                yy = cy + ht / 2 - r * dy
                quad(x + normal * 0.002, yy - dy, yy, z0, z1, normal, col, mz)

    ends = ((1, length / 2 + 0.025), (-1, -length / 2 - 0.025)) if not rear_only else ((-1, -length - 0.025),)
    for normal, fallback_x in ends:
        mount = mounts.get(normal) if mounts else None
        if mount is None:
            x, y, centre_z, pw, ph = fallback_x + shift, y0 + 0.14, 0.0, fallback_w, fallback_h
        else:
            x, y, centre_z, mount_w, mount_h = mount
            x += shift + normal * 0.012
            pw, ph = min(0.55, mount_w * 0.98), min(0.12, mount_h * 0.96)
        z0, z1 = centre_z - pw / 2, centre_z + pw / 2
        quad(x, y - ph / 2, y + ph / 2, z0, z1, normal, (236, 237, 232), centre_z)
        band = min(0.085, pw * 0.18)
        quad(x + normal * 0.001, y - ph / 2 + 0.008, y + ph / 2 - 0.008, z0 + 0.006, z0 + band, normal, (22, 72, 174), centre_z)
        text_runs("МК", x + normal * 0.003, y, band * 0.78, ph * 0.53, normal, (255, 255, 255), z0 + band / 2, centre_z)
        text_runs(code, x + normal * 0.003, y, pw - band - 0.02, ph * 0.66, normal, (18, 20, 24), centre_z + band / 2, centre_z)
    return np.asarray(pixels, np.float32), np.asarray(colours, np.float32)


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
    word, cx, cy, height, widest, colour = (carsketch.path(name) and SKETCH_SIGNS.get(name)) or SIGNS[name]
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
