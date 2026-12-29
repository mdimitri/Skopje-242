"""The shape of the street under every spot of asphalt, for the wear in gl3d.SOLID_FS: dust gathers along the edges, traffic sweeps the lanes.

Red: metres to the kerb.  Green: half the street's width.  Blue, alpha: which way lies across the street, as the cosine and sine
of twice its angle (opposite kerbs agree), shorter where no direction holds, as on junctions.
One texture holds the 8 x 8 chunks around the player.  It repeats every 960 m, so the shader reads it
straight from the world position."""
import numpy as np
import shapely as sh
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
    """The asphalt triangles of a chunk's road mesh, including the rendered heights."""
    got = _faces.get(key)
    if got is None:
        span = w.chunks.get(key, {}).get("m", {}).get(3)
        got = np.empty((0, 3, 3), np.float32)
        if span:
            pos, _, col = w.mesh_arrays(*span)
            n = len(pos) // 3
            c = col[:3 * n:3, :3].astype(np.float32)
            ids = np.flatnonzero((c[:, 1] > 30) & (c[:, 1] < 70) & (np.abs(c - c[:, 1:2] * ASPHALT) < 2.1).all(1))
            t = pos[:3 * n].reshape(-1, 3, 3)[ids]
            normal = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
            got = t[np.abs(normal[:, 1]) > .9 * np.linalg.norm(normal, axis=1)]
        _faces[key] = got
        while len(_faces) > 400:
            _faces.pop(next(iter(_faces)), None)
    return got


def _drape(paint, road):
    """Clip marking triangles to the asphalt facets below them, including sloping roads."""
    xz = paint[:, :, ::2]
    lo, hi = road[:, :, ::2].min(1), road[:, :, ::2].max(1)
    local = ((hi >= xz.min((0, 1))) & (lo <= xz.max((0, 1)))).all(1)
    boxes = sh.box(*lo[local].T, *hi[local].T)
    i, j = sh.STRtree(boxes).query(sh.box(*xz.min(1).T, *xz.max(1).T))
    tri = road[local][j].astype(float)
    n = np.cross(tri[:, 1]-tri[:, 0], tri[:, 2]-tri[:, 0])
    facing = np.sign(n[:, 1])
    n /= n[:, 1:2]
    # Reject other decks and roadside furniture with asphalt-like colours.
    near = abs(((paint[i].mean(1)-tri[:, 0])*n).sum(1)) < .20
    i, tri, n, facing = i[near], tri[near], n[near], facing[near]

    # Sutherland-Hodgman in XZ. Each clipping edge can add at most one corner.
    poly = xz[i].astype(float)
    count = np.full(len(i), 3)
    for edge in range(3):
        a, b = tri[:, edge-1, ::2], tri[:, edge, ::2]
        cross = (poly[:, :, 0]-a[:, None, 0])*(b-a)[:, None, 1] - (poly[:, :, 1]-a[:, None, 1])*(b-a)[:, None, 0]
        side = cross * facing[:, None]
        row, col = np.nonzero(np.arange(poly.shape[1]) < count[:, None])
        prev = (col-1) % count[row]
        d, e = side[row, prev], side[row, col]
        cut, keep = d*e < 0, e >= 0
        size = np.bincount(row, cut.astype(int)+keep, minlength=len(i)).astype(int)
        at = np.cumsum(cut.astype(int)+keep) - (size.cumsum()-size)[row]
        out = np.zeros((len(i), 4+edge, 2))
        out[row[keep], at[keep]-1] = poly[row[keep], col[keep]]
        start = poly[row[cut], prev[cut]]
        end = poly[row[cut], col[cut]]
        out[row[cut], at[cut]-1-keep[cut].astype(int)] = start + (end-start)*(d[cut]/(d[cut]-e[cut]))[:, None]
        count, poly = size, out

    # Fan the convex pieces and evaluate the asphalt plane at each corner.
    face, k = np.nonzero(np.arange(4) < count[:, None]-2)
    corners = poly[face[:, None], np.column_stack((np.zeros_like(k), k+1, k+2))]
    origin = tri[face, 0]
    h = origin[:, None, 1] - ((corners-origin[:, None, ::2])*n[face, None, ::2]).sum(2)
    result = np.empty((*h.shape, 3), np.float32)
    result[:, :, ::2], result[:, :, 1] = corners, h + .004
    missing = np.ones(len(paint), bool)
    area = np.cross(result[:, 1]-result[:, 0], result[:, 2]-result[:, 0])[:, 1]
    missing[i[face[area > 0]]] = False
    result = result[area > 0]
    return np.concatenate((result, paint[missing])).reshape(-1, 3)


def markings(w, key, pos, uv, col):
    mask = (col[::3, 0] == 236) & (col[::3, 1] == 233) & (col[::3, 2] == 216)
    if not mask.any():
        return pos, uv, col

    def build():
        # Faces belong to the chunk containing their centroid, not every chunk they touch.
        roads = [_asphalt(w, (key[0]+x, key[1]+z)) for x in (-1, 0, 1) for z in (-1, 0, 1)]
        return _drape(pos.reshape(-1, 3, 3)[mask], np.concatenate(roads))

    vertices = startcache.cached(w, f"paint_{key[0]}_{key[1]}", (_drape, markings, _asphalt), build, tuple(ASPHALT))
    keep = ~mask.repeat(3)
    return (np.concatenate((pos[keep], vertices)),
            np.concatenate((uv[keep], np.zeros((len(vertices), 2), uv.dtype))),
            np.concatenate((col[keep], np.broadcast_to(np.array([236, 233, 216, 255], col.dtype), (len(vertices), 4)))))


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
            t = (_asphalt(w, (key[0] + i, key[1] + j))[:, :, ::2] - lo) * FINE - .5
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
