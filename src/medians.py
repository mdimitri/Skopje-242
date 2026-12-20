"""Boulevard planting. Work in the chunk-prep thread, never per visible plant per frame."""
from pathlib import Path

import numpy as np
import shapely
from PIL import Image
from scipy.spatial import cKDTree

# Seven 4x4 sheets. Each clump has a side view and a matching bed two rows below.
SHEETS = 7
TILE = 192
QUAD = [0, 1, 2, 0, 2, 3]


def atlas():
    root = Path(__file__).resolve().parents[1] / "assets" / "textures" / "flowers"
    pixels = np.zeros(((SHEETS + 1) * TILE, 16 * TILE, 4), np.uint8)
    paths = [root / f"{i}.png" for i in range(SHEETS)] + [root.parent / "grass_blades.png"]
    for i, path in enumerate(paths):
        with Image.open(path) as sheet:
            for j in range(16):
                x, y = j % 4, j // 4
                cell = sheet.crop(tuple(round(a * sheet.width / 4) for a in (x, y, x + 1, y + 1)))
                # Inset the cutouts to prevent the next plant bleeding into their mipmaps.
                pixels[i*TILE+5:(i+1)*TILE-5, j*TILE+5:(j+1)*TILE-5] = cell.resize((TILE-10, TILE-10), Image.Resampling.LANCZOS)
    return pixels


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
    strip[:, :, 1] += .005
    p = strip[:, QUAD].reshape(-1, 3)
    # Continuous plank joints along straight runs, irrespective of how the mesh was split.
    axis = np.column_stack((n[:, 2], -n[:, 0]))
    u = (a[:, ::2] * axis).sum(1)
    length = ((strip[:, 1, ::2] - a[:, ::2]) * axis).sum(1)
    uv = np.stack((np.stack((u, u + length, u + length, u), 1),
                   np.broadcast_to([42., 42., 43., 43.], (len(a), 4))), 2)
    col = np.tile(np.array([191, 184, 168, 255], np.uint8), (len(p), 1))
    return p, uv[:, QUAD].reshape(-1, 2).astype(np.float32), col


def _plants(key, tri, a, b, length):
    # Uniform samples by triangle area, then irregular drifts of related cultivars.
    area = np.abs(np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])[:, 1]) * .5
    total = area.sum()
    if total < 1:
        return None
    rng = np.random.default_rng((key[0] * 73856093 ^ key[1] * 19349663) & 0xffffffff)
    count = min(3200, int(total * 2.6))
    t = tri[rng.choice(len(tri), count, p=area / total)]
    u, v = rng.random((2, count, 1))
    p = t[:, 0] + np.sqrt(u) * ((1 - v) * (t[:, 1] - t[:, 0]) + v * (t[:, 2] - t[:, 0]))
    x, z = p[:, 0], p[:, 2]
    drift = np.sin(.63*x + np.sin(.49*z)) + np.cos(.82*z - .32*x) + np.sin(.31*z + .2*x)
    size = rng.uniform(.38, .77, count)
    # Sample the boundary at 16 cm intervals. Allow room for the entire rotated bed and coping.
    steps = np.maximum(1, np.ceil(length / .16).astype(int))
    ix = np.repeat(np.arange(len(a)), steps)
    f = (np.arange(len(ix)) - (np.cumsum(steps)-steps)[ix]) / steps[ix]
    border = a[ix] + (b[ix] - a[ix]) * f[:, None]
    clear = cKDTree(border[:, ::2]).query(p[:, ::2])[0]
    keep = np.flatnonzero((clear > .22 + .71 * size) & (drift > rng.uniform(-2.6, 1.4, count)))
    if not len(keep):
        return None
    # Thin close pairs to avoid stacked cards. Cap even the biggest intersections.
    pairs = cKDTree(p[keep, ::2]).query_pairs(.35, output_type="ndarray")
    keep = np.delete(keep, np.unique(pairs[:, 1]))[:520]
    return cards(rng, p[keep], size[keep, None])


def cards(rng, p, size):
    """Two crossed upright clumps and a matching low rosette for overhead views."""
    x, z = p[:, 0], p[:, 2]
    patch = np.floor((x + 3*np.sin(.4*z)) / 9) * 13 + np.floor((z + 2*np.sin(.37*x)) / 8) * 17
    sheet = (patch.astype(int) + rng.choice([0, 1, 3], len(p), p=[.76, .16, .08])) % SHEETS
    variety = rng.integers(0, 8, len(p))
    theta = rng.uniform(0, np.pi, len(p))
    right = np.column_stack((np.cos(theta), np.zeros_like(theta), np.sin(theta))) * size / 2
    across = np.column_stack((-right[:, 2], right[:, 1], right[:, 0]))
    up = np.zeros_like(right)
    up[:, 1] = size[:, 0] * rng.uniform(.51, .84, len(p))
    base = p - np.array([0, .035, 0])
    bed = p + np.array([0, .018, 0])
    batches = []
    for center, dx, dy, tile in ((bed, right, across, variety + 8),
                                 (base + up/2, right, up/2, variety),
                                 (base + up/2, across, up/2, variety)):
        verts = np.stack((center-dx-dy, center+dx-dy, center+dx+dy, center-dx+dy), 1)
        uv = (np.stack((tile, sheet), 1)[:, None] + np.array([[.02,.98],[.98,.98],[.98,.02],[.02,.02]])) / (16, SHEETS + 1)
        rgba = np.empty((len(p), 4, 4), np.uint8)
        rgba[:, :, :3] = rng.integers(212, 256, (len(p), 1, 1))
        rgba[:, :, 3] = 45 if center is bed else [0, 0, 112, 112]
        batches.append((verts, uv, rgba))
    return tuple(np.concatenate(group)[:, QUAD].reshape(-1, width).astype(dtype)
                 for group, width, dtype in zip(zip(*batches), (3, 2, 4), (np.float32, np.float32, np.uint8)))


def detail(world, key, tri):
    a, b, normal, length = _outline(tri)
    if not len(a):
        return None, None
    return _edging(world, tri, a, b, normal, length), _plants(key, tri, a, b, length)
