"""Boulevard planting. Work in the chunk-prep thread, never per visible plant per frame."""
from pathlib import Path
import zlib

import numpy as np
import shapely
from PIL import Image
from scipy.spatial import cKDTree

# Seven 4x4 sheets. Each clump has a side view and a matching bed two rows below.
RECESS = .05
SHEETS = 7
TILE = 256
QUAD = [0, 1, 2, 0, 2, 3]
_ATLAS_CACHE = {}


def _clean_cell(rgba_u8):
    """Un-premultiply white-matted edges and dilate pure interior RGB into transparent pixels (zero mipmap halo)."""
    arr = rgba_u8.astype(np.float32)
    rgb = arr[:, :, :3].copy()
    alpha = arr[:, :, 3] / 255.0
    h, w = alpha.shape
    # Un-premultiply semi-transparent pixels matted against white in source sheets
    semi = (alpha > 0.08) & (alpha < 0.96)
    a_safe = np.maximum(alpha, 0.22)[..., None]
    unpre = np.clip((rgb - 255.0 * (1.0 - alpha[..., None])) / a_safe, 0.0, 255.0)
    rgb = np.where(semi[..., None], unpre, rgb)

    min_c = rgb.min(axis=2)
    chroma = rgb.max(axis=2) - min_c
    core = (alpha > 0.84) & ~((min_c > 212.0) & (chroma < 24.0))
    eroded = core.copy()
    eroded[1:-1, 1:-1] = core[1:-1, 1:-1] & core[:-2, 1:-1] & core[2:, 1:-1] & core[1:-1, :-2] & core[1:-1, 2:]
    valid = eroded | ((alpha > 0.70) & (min_c < 145.0))
    for _ in range(10):
        if valid.all():
            break
        acc = np.zeros_like(rgb)
        cnt = np.zeros((h, w, 1), dtype=np.float32)
        for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            sy0, sy1 = max(0, -dy), min(h, h - dy)
            sx0, sx1 = max(0, -dx), min(w, w - dx)
            ty0, ty1 = max(0, dy), min(h, h + dy)
            tx0, tx1 = max(0, dx), min(w, w + dx)
            vs = valid[sy0:sy1, sx0:sx1][..., None]
            acc[ty0:ty1, tx0:tx1] += rgb[sy0:sy1, sx0:sx1] * vs
            cnt[ty0:ty1, tx0:tx1] += vs
        newly = (~valid) & (cnt[..., 0] > 0)
        rgb[newly] = acc[newly] / cnt[newly]
        valid |= newly
    out = np.zeros((h, w, 4), dtype=np.uint8)
    out[:, :, :3] = np.clip(rgb, 0, 255).astype(np.uint8)
    out[:, :, 3] = np.clip(alpha * 255.0, 0, 255).astype(np.uint8)
    return out


def atlas():
    if "alb" not in _ATLAS_CACHE:
        root = Path(__file__).resolve().parents[1] / "assets" / "textures" / "flowers"
        pixels = np.zeros(((SHEETS + 1) * TILE, 16 * TILE, 4), np.uint8)
        paths = [root / f"{i}.png" for i in range(SHEETS)] + [root.parent / "grass_blades.png"]
        for i, path in enumerate(paths):
            with Image.open(path) as sheet:
                sheet = sheet.convert("RGBA")
                for j in range(16):
                    x, y = j % 4, j // 4
                    cell = sheet.crop(tuple(round(a * sheet.width / 4) for a in (x, y, x + 1, y + 1)))
                    resized = np.asarray(cell.resize((TILE - 10, TILE - 10), Image.Resampling.LANCZOS), np.uint8)
                    pixels[i*TILE+5:(i+1)*TILE-5, j*TILE+5:(j+1)*TILE-5] = _clean_cell(resized)
        _ATLAS_CACHE["alb"] = pixels
    return _ATLAS_CACHE["alb"]


def pbr_atlas():
    """Companion PBR map (RG = micro-normals, B = blade/petal translucency, A = micro-AO) for grass & flowers."""
    if "pbr" not in _ATLAS_CACHE:
        alb = atlas()
        rgb = alb[:, :, :3].astype(np.float32)
        lum = (rgb[:, :, 0] * 0.2126 + rgb[:, :, 1] * 0.7152 + rgb[:, :, 2] * 0.0722) / 255.0
        dx = np.zeros_like(lum)
        dy = np.zeros_like(lum)
        dx[:, 1:-1] = (lum[:, 2:] - lum[:, :-2]) * 2.6
        dy[1:-1, :] = (lum[2:, :] - lum[:-2, :]) * 2.6
        nlen = np.sqrt(dx * dx + dy * dy + 1.0) + 1e-6
        chroma = rgb.max(axis=2) - rgb.min(axis=2)
        trans = np.clip((chroma / 48.0) * (0.45 + 0.55 * lum), 0.0, 1.0)
        ao = np.clip(0.54 + 0.52 * lum, 0.36, 1.0)
        out = np.empty_like(alb)
        out[:, :, 0] = np.clip(((-dx / nlen) * 0.5 + 0.5) * 255.0, 0, 255).astype(np.uint8)
        out[:, :, 1] = np.clip(((-dy / nlen) * 0.5 + 0.5) * 255.0, 0, 255).astype(np.uint8)
        out[:, :, 2] = np.clip(trans * 255.0, 0, 255).astype(np.uint8)
        out[:, :, 3] = np.clip(ao * 255.0, 0, 255).astype(np.uint8)
        _ATLAS_CACHE["pbr"] = out
    return _ATLAS_CACHE["pbr"]


def _outline(tri):
    """Cancel paired triangle edges. Return the perimeter, inward normals and edge lengths."""
    a = tri.reshape(-1, 3)
    b = tri[:, [1, 2, 0]].reshape(-1, 3)
    ids = np.round(a[:, ::2] * 1000).astype(np.int64)
    ids = (ids[:, 0] << 32) + ids[:, 1]
    ends = np.stack((ids, np.roll(ids.reshape(-1, 3), -1, 1).ravel()), 1)
    _, first, counts = np.unique(np.sort(ends, axis=1), axis=0, return_index=True, return_counts=True)
    idx = first[counts == 1]
    a, b = a[idx], b[idx]
    d = b - a
    length = np.hypot(d[:, 0], d[:, 2])
    n = np.column_stack((-d[:, 2], np.zeros_like(length), d[:, 0])) / np.maximum(length[:, None], .001)
    opposite = tri[idx // 3, (idx + 2) % 3]
    height = ((opposite - a) * n).sum(1)
    n[height < 0] *= -1
    return a, b, n, length


def _edging(world, tri, a, b, normal, length):
    """Concrete coping with a narrow bevel. Keep the whole strip inside the raised surface."""
    # Use the actual outline to constrain miters even at narrow noses and refuge cuts.
    surface = shapely.STRtree(shapely.polygons(tri[:, :, ::2]))
    keep = length > .025
    a, b, n = a[keep], b[keep], normal[keep]
    # Share the corner bisector, limiting the extension at tight noses.
    points = np.concatenate((a, b))
    _, inv = np.unique(points[:, ::2], axis=0, return_inverse=True)
    inv = inv.ravel()
    normals = np.tile(n, (2, 1))
    v = np.stack([np.bincount(inv, weights=c) for c in normals.T], 1)[inv]
    v /= np.maximum((v * normals).sum(1, keepdims=True), .85)
    ia, ib = np.split(points + .19 * v, 2)
    strip = np.stack((a, b, ib, ia), 1).astype(np.float32)
    pending = np.arange(len(strip))
    for _ in range(5):
        inner = strip[pending, 2:, ::2]
        probes = np.column_stack((inner, inner.mean(axis=1, keepdims=True)))
        hit = surface.query(shapely.points(probes.reshape(-1, 2)), predicate="intersects")[0]
        covered = np.zeros(probes.shape[:2], bool)
        covered.flat[hit] = True
        pending = pending[~covered.all(axis=1)]
        if not len(pending):
            break
        strip[pending, 2:] = .5 * (strip[pending, 2:] + strip[pending, 1::-1])
    if len(pending):
        strip, a, n = (np.delete(x, pending, axis=0) for x in (strip, a, n))
    if not len(strip):
        return None
    strip[:, 2:, 1] = world.th_v(strip[:, 2:, 0].ravel(), strip[:, 2:, 2].ravel()).reshape(-1, 2) + .35
    # The outer edge stays at RoadNet height. The inward face retains the lowered bed.
    inside = strip[:, [3, 2, 2, 3]].copy()
    inside[:, 2:, 1] -= RECESS
    p = np.concatenate((strip, inside))[:, QUAD].reshape(-1, 3)
    # Continuous plank joints along straight runs, irrespective of how the mesh was split.
    axis = np.column_stack((n[:, 2], -n[:, 0]))
    u = (a[:, ::2] * axis).sum(1)
    length = ((strip[:, 1, ::2] - a[:, ::2]) * axis).sum(1)
    uv = np.stack((np.stack((u, u + length, u + length, u), 1),
                   np.broadcast_to([42., 42., 43., 43.], (len(a), 4))), 2)
    uv = np.concatenate((uv, uv))
    col = np.tile(np.array([191, 184, 168, 255], np.uint8), (len(p), 1))
    col[len(p)//2:, :3] = (139, 133, 119)
    return p, uv[:, QUAD].reshape(-1, 2).astype(np.float32), col


def _plants(world, key, tri, a, b, length):
    # Uniform samples by triangle area, then irregular drifts of related cultivars.
    area = np.abs(np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])[:, 1]) * .5
    total = area.sum()
    if total < 1:
        return None
    rng = np.random.default_rng((key[0] * 73856093 ^ key[1] * 19349663) & 0xffffffff)
    count = min(12000, int(total * 10))
    t = tri[rng.choice(len(tri), count, p=area / total)]
    u, v = rng.random((2, count, 1))
    p = t[:, 0] + np.sqrt(u) * ((1 - v) * (t[:, 1] - t[:, 0]) + v * (t[:, 2] - t[:, 0]))
    candidates = min(3200, int(total * 2.6))
    x, z = p[:candidates, 0], p[:candidates, 2]
    drift = np.sin(.63*x + np.sin(.49*z)) + np.cos(.82*z - .32*x) + np.sin(.31*z + .2*x)
    size = rng.uniform(.38, .77, count)
    # Sample the boundary at 16 cm intervals. Allow room for the entire rotated bed and coping.
    steps = np.maximum(1, np.ceil(length / .16).astype(int))
    ix = np.repeat(np.arange(len(a)), steps)
    f = (np.arange(len(ix)) - (np.cumsum(steps)-steps)[ix]) / steps[ix]
    border = a[ix] + (b[ix] - a[ix]) * f[:, None]
    clear = cKDTree(border[:, ::2]).query(p[:, ::2])[0]
    # At tapered ends the half-metre wheel map can disagree with the triangle boundary.
    # Read each compressed tile once here, keeping the driving thread's cache untouched.
    tiles = getattr(world, "road_surface_tiles", None)
    if tiles:
        ix, iz = np.floor(p[:, ::2] * 2).astype(np.int32).T
        for tx in np.unique(ix // 600):
            for tz in np.unique(iz // 600):
                sel = (ix // 600 == tx) & (iz // 600 == tz)
                raw = tiles.get((tx, tz))
                if raw is not None:
                    tile = np.frombuffer(zlib.decompress(raw), np.uint8).reshape(600, 600)
                    clear[sel] *= tile[iz[sel] % 600, ix[sel] % 600] == 35
                else:
                    clear[sel] = 0
    keep = np.flatnonzero((clear[:candidates] > .22 + .71 * size[:candidates]) &
                          (drift > rng.uniform(-2.6, 1.4, count)[:candidates]))
    if not len(keep):
        return None
    # Thin close pairs to avoid stacked cards. Cap even the biggest intersections.
    pairs = cKDTree(p[keep, ::2]).query_pairs(.35, output_type="ndarray")
    keep = np.delete(keep, np.unique(pairs[:, 1]))[:520]
    flowers = cards(rng, p[keep], size[keep, None])
    # Low, upright grass on the raised bed cannot use the ground-level grass mask.
    ids = np.flatnonzero(clear > .48)[:6000]
    turf = p[ids]
    n = len(ids)
    dist = cKDTree(p[keep, ::2]).query(turf[:, ::2], distance_upper_bound=.8)[0]
    height = rng.uniform(.28, .425, n) * (.53 + .47 * np.clip((dist - .23) / .55, 0, 1))
    width = np.minimum.reduce((rng.uniform(.28, .43, n), height * .97, clear[ids] - .32))
    # Slots 128–143 reuse the grass row without widening onto the curb at distance.
    blades = sprites(turf, width, height, rng.integers(128, 136, n), rng.integers(176, 230, (n, 1)))
    return tuple(np.concatenate(pair) for pair in zip(flowers, blades))


def sprites(roots, half_width, height, tile, tint):
    """One GPU billboard per root. UV signs are corners, magnitudes are metres, alpha is the atlas slot."""
    n = len(roots)
    uv = np.empty((n, 4, 2), np.float32)
    uv[:, :, 0] = half_width[:, None] * [-1, 1, 1, -1]
    uv[:, :, 1] = height[:, None] * [-1, -1, 1, 1]
    col = np.empty((n, 4, 4), np.uint8)
    col[:, :, :3] = tint[:, None]
    col[:, :, 3] = tile[:, None]
    return (np.repeat(roots.astype(np.float32), 6, axis=0),
            uv[:, QUAD].reshape(-1, 2), col[:, QUAD].reshape(-1, 4))


def cards(rng, p, size):
    """Matched side and overhead views are eight atlas slots apart."""
    x, z = p[:, 0], p[:, 2]
    # Warped 3 m planting groups share a cultivar, with occasional companion blooms.
    # Hash world cells so a bed keeps its palette across chunk boundaries.
    i = np.floor((x + 1.4*np.sin(.6*z)) / 3.4).astype(np.int64)
    j = np.floor((z + 1.2*np.sin(.51*x)) / 3.1).astype(np.int64)
    patch = (i * 73856093 ^ j * 19349663) & 0xffffffff
    patch ^= patch >> 13
    sheet = (patch // 8) % SHEETS
    variety = (patch + (rng.random(len(p)) < .14)) % 8
    size = np.minimum(size, size * .5 + size.mean() * (.4 + .2 * ((patch >> 9) % 17)[:, None] / 16))
    width = size[:, 0]
    return sprites(p, width * .5, width * rng.uniform(.59, .82, len(p)),
                   sheet * 16 + variety, rng.integers(212, 256, (len(p), 1)))


def detail(world, key, tri):
    a, b, normal, length = _outline(tri)
    if not len(a):
        return None, None
    edging = _edging(world, tri, a, b, normal, length)
    bed = tri.copy()
    bed[:, :, 1] -= RECESS
    return edging, _plants(world, key, bed, a, b, length)
