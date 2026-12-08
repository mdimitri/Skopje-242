"""Barriers, parapets and other upright solids standing on drawn asphalt (bridge decks above all).

    python3 tools/bridge_audit.py data/cache/world_s [--frac 1.0] [--top 12] [--min-h 0.35]

Per chunk (plus its 8 neighbours, so nothing is lost at borders): every up-facing asphalt-coloured triangle is rasterised (0.2 m) with its
height; every non-asphalt triangle that is (nearly) vertical, whose foot sits on that asphalt (+-6 cm) and which rises at least --min-h above it
is a "standing" solid.  Output: count and worst spots, split into elevated (deck) and ground-level asphalt.  Target: 0.
"""
import argparse
import os
import pickle

import numpy as np

MAT_SOLID = 3
G = 0.2


def load(world):
    with open(os.path.join(world, "chunks.pkl"), "rb") as f:
        chunks = pickle.load(f)
    chunks = chunks.get("chunks", chunks)
    mm = np.memmap(os.path.join(world, "meshes.bin"), dtype=np.uint8, mode="r")
    out = {}
    for key, ch in chunks.items():
        if not ch or MAT_SOLID not in ch.get("m", {}):
            continue
        off, n = ch["m"][MAT_SOLID]
        pos = np.frombuffer(mm[off: off + n * 12], dtype=np.float32).reshape(n, 3)
        col = np.frombuffer(mm[off + n * 20: off + n * 24], dtype=np.uint8).reshape(n, 4)
        m = n // 3
        out[key] = (pos[:m * 3].reshape(m, 3, 3).astype(np.float64), col[:m * 3].reshape(m, 3, 4)[:, 0, :3].astype(int))
    return out


def is_asp(c):
    return (c[:, 0] <= 135) & (c[:, 2] >= c[:, 0]) & (c[:, 2] - c[:, 0] >= 2)


def raster_tri(t, grid, x0, z0):
    a, b, c = [((t[j, 0] - x0) / G, (t[j, 2] - z0) / G) for j in range(3)]
    xs, zs = [a[0], b[0], c[0]], [a[1], b[1], c[1]]
    ix0, ix1, iz0, iz1 = int(min(xs)), int(max(xs)) + 1, int(min(zs)), int(max(zs)) + 1
    gx, gz = np.meshgrid(np.arange(ix0, ix1 + 1) + 0.5, np.arange(iz0, iz1 + 1) + 0.5)
    d = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
    if abs(d) < 1e-9:
        return
    l1 = ((b[1] - c[1]) * (gx - c[0]) + (c[0] - b[0]) * (gz - c[1])) / d
    l2 = ((c[1] - a[1]) * (gx - c[0]) + (a[0] - c[0]) * (gz - c[1])) / d
    m = (l1 >= 0) & (l2 >= 0) & (1 - l1 - l2 >= 0)
    y = l1 * t[0, 1] + l2 * t[1, 1] + (1 - l1 - l2) * t[2, 1]
    sub = grid[iz0:iz0 + m.shape[0], ix0:ix0 + m.shape[1]]
    m, y = m[:sub.shape[0], :sub.shape[1]], y[:sub.shape[0], :sub.shape[1]]
    sub[m] = np.maximum(sub[m], y[m])


def audit(chunks, key, min_h):
    kx, ky = key
    own = chunks[key]
    near = [chunks[(kx + i, ky + j)] for i in (-1, 0, 1) for j in (-1, 0, 1) if (kx + i, ky + j) in chunks]
    T = np.concatenate([n[0] for n in near])
    C = np.concatenate([n[1] for n in near])
    e1, e2 = T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]
    nrm = np.cross(e1, e2)
    ln = np.linalg.norm(nrm, axis=1) + 1e-12
    ny = nrm[:, 1] / ln
    asp = is_asp(C) & (np.abs(ny) > 0.97)
    if not asp.any():
        return []
    x0, z0 = T[asp][:, :, 0].min() - 1, T[asp][:, :, 2].min() - 1
    W, H = int((T[asp][:, :, 0].max() - x0) / G) + 3, int((T[asp][:, :, 2].max() - z0) / G) + 3
    if W * H > 12_000_000:
        return []
    grid = np.full((H, W), -1e9, np.float32)
    for t in T[asp]:
        raster_tri(t, grid, x0, z0)
    T2, C2 = own
    e1, e2 = T2[:, 1] - T2[:, 0], T2[:, 2] - T2[:, 0]
    nrm = np.cross(e1, e2)
    ln = np.linalg.norm(nrm, axis=1) + 1e-12
    wall = (np.abs(nrm[:, 1] / ln) < 0.5) & ~is_asp(C2)
    res = []
    for k in np.nonzero(wall)[0]:
        t = T2[k]
        lo, hi = t[:, 1].min(), t[:, 1].max()
        if hi - lo < min_h * 0.8:
            continue
        el = max(np.linalg.norm(t[1] - t[0]), np.linalg.norm(t[2] - t[1]), np.linalg.norm(t[0] - t[2]))
        if 0.5 * np.linalg.norm(np.cross(t[1] - t[0], t[2] - t[0])) < 0.04 * el * el:
            continue                                                  # a sliver (near-collinear corners), not a wall
        for p in (t[t[:, 1].argmin()], t.mean(0)):               # the foot corner and the centre
            ix, iz = int((p[0] - x0) / G), int((p[2] - z0) / G)
            if 3 <= ix < W - 3 and 3 <= iz < H - 3:
                win = grid[iz - 3:iz + 4, ix - 3:ix + 4]
                g = grid[iz, ix]
                if win.min() > -1e8 and win.max() - win.min() < 0.3 and abs(lo - g) < 0.06 and hi - g >= min_h:   # well inside the asphalt (>0.6 m from its edge)
                    res.append((float(p[0]), float(p[2]), float(g), float(hi - g), tuple(int(v) for v in C2[k])))
                    break
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("world")
    ap.add_argument("--frac", type=float, default=1.0)
    ap.add_argument("--top", type=int, default=12)
    ap.add_argument("--min-h", type=float, default=0.5)
    a = ap.parse_args()
    chunks = load(a.world)
    allr = []
    for key in chunks:
        if a.frac < 1.0 and ((key[0] * 7919 + key[1] * 104729) % 1000) >= a.frac * 1000:
            continue
        allr += audit(chunks, key, a.min_h)
    cols = {}
    for r in allr:
        cols[r[4]] = cols.get(r[4], 0) + 1
    print(f"upright faces standing on asphalt: {len(allr)}")
    for c, n in sorted(cols.items(), key=lambda q: -q[1])[:8]:
        print(f"  colour {c}: {n}")
    for r in sorted(allr, key=lambda q: -q[3])[:a.top]:
        print(f"  x={r[0]:.1f} z={r[1]:.1f} deck_y={r[2]:.2f} rises {r[3]:.2f} m colour {r[4]}")


if __name__ == "__main__":
    main()
