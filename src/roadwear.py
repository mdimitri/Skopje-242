"""The shape of the street under every spot of asphalt, for the wear in gl3d.SOLID_FS: dust gathers along the edges, traffic sweeps the lanes.

Red: metres to the kerb.  Green: half the street's width.  Blue, alpha: which way lies across the street, as the cosine and sine
of twice its angle (opposite kerbs agree), shorter where no direction holds, as on junctions.
One texture holds the 8 x 8 chunks around the player.  It repeats every 960 m, so the shader reads it
straight from the world position."""
import numpy as np
import pyray as rl
from PIL import Image, ImageDraw
from scipy.ndimage import distance_transform_edt, gaussian_filter, maximum_filter
import startcache

SIDE, RES, FINE = 8, 2, 4                  # chunks along the texture, its pixels per metre, pixels per metre while measuring
REACH = 16.0                               # metres that fill the 8 bits (gl3d.SOLID_FS)
ASPHALT = np.array((57, 61, 66)) / 61      # tools/roadvault/road_candidate.py, any shade of it

_faces, _fields, _slots = {}, {}, {}
_texture = None


def _asphalt(w, key):
    """The asphalt triangles of a chunk's road mesh, seen from above."""
    got = _faces.get(key)
    if got is None:
        span = w.chunks.get(key, {}).get("m", {}).get(3)
        got = np.empty((0, 3, 2), np.float32)
        if span:
            pos, _, col = w.mesh_arrays(*span)
            n = len(pos) // 3
            c = col[:3 * n:3, :3].astype(np.float32)
            ids = np.flatnonzero((c[:, 1] > 30) & (c[:, 1] < 70) & (np.abs(c - c[:, 1:2] * ASPHALT) < 2.1).all(1))
            t = pos[:3 * n].reshape(-1, 3, 3)[ids]
            normal = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
            got = t[np.abs(normal[:, 1]) > .9 * np.linalg.norm(normal, axis=1)][:, :, ::2]
        _faces[key] = got
        while len(_faces) > 400:
            _faces.pop(next(iter(_faces)), None)
    return got


def measure(w, key):
    """Work out a chunk's distances; runs on the chunk-prep thread."""
    if key in _fields:
        return
    _fields[key] = startcache.cached(w, f"roadwear_{key[0]}_{key[1]}",
                                    (_measure, _asphalt, _halve, _street),
                                    lambda: _measure(w, key), (w.chunk, REACH, FINE, RES, tuple(ASPHALT)))


def _measure(w, key):
    pad = int(REACH)
    n = int(w.chunk + 2 * pad) * FINE
    img = Image.new("1", (n, n))
    draw = ImageDraw.Draw(img)
    lo = np.multiply(key, w.chunk) - pad
    for i in (-1, 0, 1):
        for j in (-1, 0, 1):
            t = (_asphalt(w, (key[0] + i, key[1] + j)) - lo) * FINE - .5
            t = t[((t.max(1) > 0) & (t.min(1) < n)).all(1)]
            for face in t.reshape(-1, 6).tolist():
                draw.polygon(face, fill=1)
    d = distance_transform_edt(np.asarray(img)) / FINE
    k = FINE // RES
    near = _halve(d, k)[pad * RES:-pad * RES, pad * RES:-pad * RES]
    out = np.empty(near.shape + (4,), np.uint8)
    out[..., 0] = np.minimum(near * (255 / REACH), 255)
    out[..., 1:] = np.repeat(np.repeat(_street(_halve(d, FINE)), RES, 0), RES, 1)[pad * RES:-pad * RES, pad * RES:-pad * RES]
    return out


def _halve(d, k):
    return d.reshape(d.shape[0] // k, k, -1, k).mean((1, 3))


def _street(d):
    """Half width and direction, from the distances at one pixel per metre."""
    out = np.zeros(d.shape + (3,), np.uint8)
    out[..., 0], out[..., 1:] = 80, 128
    middle = (d > 1) & (d >= maximum_filter(d, 3) - .3)               # the line furthest from both kerbs
    if middle.any():
        road = (d > .3).astype(np.float32)
        i, j = distance_transform_edt(~middle, return_distances=False, return_indices=True)
        soft = lambda a: gaussian_filter(a * road, 3.0) / np.maximum(gaussian_filter(road, 3.0), .02)
        out[..., 0] = np.clip(soft(d[i, j]) * (255 / REACH), 0, 255)
        gy, gx = np.gradient(d)
        for n, a in enumerate((gx * gx - gy * gy, 2 * gx * gy)):
            out[..., 1 + n] = np.clip(128 + 127 * soft(a), 0, 255)
    return out


def texture(w):
    global _texture
    if _texture is None:
        n = int(w.chunk) * RES * SIDE
        img = rl.gen_image_color(n, n, rl.BLACK)
        rl.image_format(img, rl.PIXELFORMAT_UNCOMPRESSED_R8G8B8A8)
        _texture = rl.load_texture_from_image(img)
        rl.unload_image(img)
        rl.set_texture_filter(_texture, rl.TEXTURE_FILTER_BILINEAR)
        rl.set_texture_wrap(_texture, rl.TEXTURE_WRAP_REPEAT)
    return _texture


def place(w, centre, budget=4):
    """Upload the measured chunks around `centre` that are not in the texture yet, a few per frame."""
    if _texture is None:
        return
    n = int(w.chunk) * RES
    h = SIDE // 2
    for i in range(centre[0] - h, centre[0] + h):
        for j in range(centre[1] - h, centre[1] + h):
            slot = i % SIDE, j % SIDE
            if _slots.get(slot) != (i, j) and (i, j) in _fields:
                rl.update_texture_rec(_texture, rl.Rectangle(slot[0] * n, slot[1] * n, n, n),
                                      rl.ffi.cast("void *", rl.ffi.from_buffer(_fields[i, j])))
                _slots[slot] = i, j
                budget -= 1
                if not budget:
                    return
    for key in [k for k in list(_fields) if max(abs(k[0] - centre[0]), abs(k[1] - centre[1])) > 40]:
        _fields.pop(key, None)                # (measured again when the player comes back)
