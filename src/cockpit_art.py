"""Split the generated cockpit sheets into the textures used by the live layers."""
import io
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
import pyray as rl


ROOT = Path(__file__).resolve().parents[1] / "assets" / "interiors"
SHEETS = {int(p.parent.name[7:]): p for p in ROOT.glob("vehicle*/cockpit-atlas.png")}
PARTS = ("wheel", "turn", "lights", "gps", "left", "rear")


def _texture(pixels):
    buf = io.BytesIO()
    Image.fromarray(pixels).save(buf, format="PNG", compress_level=1)
    data = buf.getvalue()
    image = rl.load_image_from_memory(".png", rl.ffi.from_buffer("unsigned char[]", data), len(data))
    try:
        texture = rl.load_texture_from_image(image)
        rl.set_texture_filter(texture, rl.TEXTURE_FILTER_BILINEAR)
        return texture
    finally:
        rl.unload_image(image)


def _sprite(pixels):
    """Trim the cell gutters and remove the pale flat backdrop from opaque sheets."""
    pixels = pixels.copy()
    alpha = pixels[..., 3]
    luma = pixels[..., :3].mean(axis=2)
    border = np.concatenate((pixels[0], pixels[-1], pixels[:, 0], pixels[:, -1]))
    if np.median(border[:, 3]) > 120 and np.median(border[:, :3]) > 115:
        alpha[:] = np.minimum(alpha, np.clip((165 - luma) * 5, 0, 255).astype(np.uint8))
    # Some sheets have bright vertical rules between cells. A rule at the
    # crop edge would otherwise rotate with the wheel or outline the GPS.
    dividers = np.mean((luma > 125) & (alpha > 90), axis=0) > 0.45
    margin = max(1, pixels.shape[1] // 8)
    dividers[margin:-margin] = False
    alpha[:, dividers] = 0
    alpha[alpha < 22] = 0
    yy, xx = np.where(alpha > 75)
    if len(xx):
        return pixels[yy.min():yy.max() + 1, xx.min():xx.max() + 1]
    return pixels


def _cabin(cabin):
    h, w = cabin.shape[:2]
    cabin[..., 3][cabin[..., 3] < 28] = 0
    windshield = cabin[:, w // 2, 3]
    open_rows = np.flatnonzero(windshield[:int(h * 0.68)] < 64)
    sill = float(open_rows[-1] / h) if open_rows.size else 0.48
    # Flood from the outer door glass, keeping the forward aperture outside
    # either mask even when an imperfect generated edge joins their alpha.
    alpha = Image.fromarray(cabin[..., 3]).resize((320, 180), Image.Resampling.BOX)
    window = np.array(alpha) < 70
    mask = np.zeros((180, 320, 4), dtype=np.uint8)
    mask[..., 3] = 255
    for channel, target in enumerate((28, 291)):
        isolated = window.copy()
        if channel == 0:
            isolated[:, 70:] = False
        else:
            isolated[:, :250] = False
        yy, xx = np.where(isolated[35:105])
        if xx.size:
            i = np.argmin((xx - target) ** 2 + (yy - 43) ** 2)
            filled = Image.fromarray(isolated.astype(np.uint8)).copy()
            ImageDraw.floodfill(filled, (int(xx[i]), int(yy[i]) + 35), 255)
            mask[..., channel] = np.where(np.array(filled) == 255, 255, 0)
    return _texture(cabin), max(0.39, min(0.58, sill)), _texture(mask)


def load_cabin(path):
    with Image.open(path) as image:
        return _cabin(np.array(image.convert("RGBA")))


def load(kind):
    with Image.open(SHEETS[kind]) as image:
        pixels = np.array(image.convert("RGBA"))
    h, w = pixels.shape[:2]
    premultiplied = pixels[..., :3].astype(np.float32) * (pixels[..., 3:4] / 255)
    difference = np.abs(np.diff(premultiplied, axis=0)).mean(axis=(1, 2))
    start = int(h * 0.66)
    split = start + int(difference[start:int(h * 0.89)].argmax()) + 1
    cabin, sill, mask = _cabin(pixels[:split])
    borders = [int(f * w) for f in (0, .155, .315, .48, .648, .82, 1)]
    sprites = {
        part: _texture(_sprite(pixels[split + 4:, left + 4:right - 4]))
        for part, left, right in zip(PARTS, borders, borders[1:])
    }
    return cabin, sprites, sill, mask
