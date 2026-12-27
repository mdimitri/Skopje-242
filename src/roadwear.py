"""How far every spot of asphalt is from its kerb, for the wear in gl3d.SOLID_FS: dust gathers along the edges, the lanes stay cleaner.

One 8-bit texture holds the distances of the 8 x 8 chunks around the player.  It repeats every 960 m, so the shader reads it
straight from the world position."""
import numpy as np
import pyray as rl
from PIL import Image, ImageDraw
from scipy.ndimage import distance_transform_edt

SIDE, RES, FINE = 8, 2, 4                  # chunks along the texture, its pixels per metre, pixels per metre while measuring
REACH = 8.0                                # metres that fill the 8 bits (gl3d.SOLID_FS)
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
    d = distance_transform_edt(np.asarray(img))[pad * FINE:-pad * FINE, pad * FINE:-pad * FINE] / FINE
    k = FINE // RES
    d = d.reshape(d.shape[0] // k, k, -1, k).mean((1, 3))
    _fields[key] = np.ascontiguousarray(np.minimum(d * (255 / REACH), 255).astype(np.uint8))


def texture(w):
    global _texture
    if _texture is None:
        n = int(w.chunk) * RES * SIDE
        img = rl.gen_image_color(n, n, rl.BLACK)
        rl.image_format(img, rl.PIXELFORMAT_UNCOMPRESSED_GRAYSCALE)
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
