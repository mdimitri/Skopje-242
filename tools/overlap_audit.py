"""Building parts over road asphalt / pavement.

    python3 tools/overlap_audit.py data/cache/world_s [--frac 0.1] [--top 15] [--clear 4.0]

Rule (Martin): nothing but flat paint may stand on the roadway.  For the sampled chunks every building triangle (all
materials except 3, taken from the per-building spans in chunk["lod"]) is sampled on a 0.5 m grid; a sample that lies over a
road/pavement top (material 3, up-facing triangles, 0.25 m raster) with its height between the surface and surface + --clear
metres is an overlap.  Samples higher than that are canopies / overhangs and are counted separately.
Output: sample area (m2) by class, the worst buildings with a position, and a count of buildings affected.
"""
import argparse
import os
import pickle

import numpy as np

G = 0.25
SOLID = 3


def raster_tris(tris, x0, z0, nx, nz, ymax, ymin):
    """Fill ymax / ymin (nz, nx) with the heights of up-facing triangles (tris (n,3,3))."""
    for a, b, c in tris:
        xs = (a[0], b[0], c[0])
        zs = (a[2], b[2], c[2])
        i0, i1 = int((min(xs) - x0) / G), int((max(xs) - x0) / G) + 1
        j0, j1 = int((min(zs) - z0) / G), int((max(zs) - z0) / G) + 1
        i0, j0 = max(i0, 0), max(j0, 0)
        i1, j1 = min(i1, nx - 1), min(j1, nz - 1)
        if i1 < i0 or j1 < j0:
            continue
        gx, gz = np.meshgrid(x0 + (np.arange(i0, i1 + 1) + 0.5) * G, z0 + (np.arange(j0, j1 + 1) + 0.5) * G)
        d = (b[2] - c[2]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[2] - c[2])
        if abs(d) < 1e-9:
            continue
        l1 = ((b[2] - c[2]) * (gx - c[0]) + (c[0] - b[0]) * (gz - c[2])) / d
        l2 = ((c[2] - a[2]) * (gx - c[0]) + (a[0] - c[0]) * (gz - c[2])) / d
        l3 = 1 - l1 - l2
        m = (l1 >= -0.02) & (l2 >= -0.02) & (l3 >= -0.02)
        if not m.any():
            continue
        y = l1 * a[1] + l2 * b[1] + l3 * c[1]
        sl = (slice(j0, j1 + 1), slice(i0, i1 + 1))
        ymax[sl] = np.where(m, np.maximum(ymax[sl], y), ymax[sl])
        ymin[sl] = np.where(m, np.minimum(ymin[sl], y), ymin[sl])


def sample_tris(t, step=0.5):
    """Points (n,3) on triangles t (k,3,3): barycentric lattice, spacing ~step."""
    out, wt = [], []
    for a, b, c in t:
        la = max(np.linalg.norm(b - a), np.linalg.norm(c - a), np.linalg.norm(c - b))
        n = max(1, int(la / step))
        area = 0.5 * np.linalg.norm(np.cross(b - a, c - a))
        k0 = len(out)
        for i in range(n + 1):
            for j in range(n + 1 - i):
                u, v = (i + 0.33) / (n + 1), (j + 0.33) / (n + 1)
                if u + v < 1:
                    out.append(a + (b - a) * u + (c - a) * v)
        wt += [area / max(1, len(out) - k0)] * (len(out) - k0)
        if len(out) > 400000:
            break
    return np.array(out, np.float64).reshape(-1, 3), np.array(wt, np.float64)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("world")
    ap.add_argument("--frac", type=float, default=0.1)
    ap.add_argument("--top", type=int, default=15)
    ap.add_argument("--erode", type=int, default=2, help="cells (0.25 m) a sample must be inside the road area")
    ap.add_argument("--clear", type=float, default=4.0)
    a = ap.parse_args()
    chunks = pickle.load(open(os.path.join(a.world, "chunks.pkl"), "rb"))["chunks"]
    mm = np.memmap(os.path.join(a.world, "meshes.bin"), dtype=np.uint8, mode="r")
    CH = 120.0

    def verts(ch, m, s=0, n=None):
        off, cnt = ch["m"][m]
        n = cnt - s if n is None else n
        return np.frombuffer(mm[off + s * 12: off + (s + n) * 12], dtype=np.float32).reshape(n, 3)

    keys = sorted(chunks)
    pick = [k for k in keys if chunks[k] and chunks[k].get("lod") and ((k[0] * 7919 + k[1] * 104729) % 1000) < a.frac * 1000]
    tot = dict(low=0.0, high=0.0, cells=0)
    per_b = []
    for key in pick:
        x0, z0 = key[0] * CH - 8, key[1] * CH - 8
        nx = nz = int((CH + 16) / G) + 1
        ymax = np.full((nz, nx), -1e9, np.float32)
        ymin = np.full((nz, nx), 1e9, np.float32)
        for dk in [(dx, dz) for dx in (-1, 0, 1) for dz in (-1, 0, 1)]:
            ch = chunks.get((key[0] + dk[0], key[1] + dk[1]))
            if not ch or SOLID not in ch.get("m", {}):
                continue
            v = verts(ch, SOLID).reshape(-1, 3, 3)
            own = np.zeros(len(v) * 3, bool)                                   # mat-3 spans owned by a building (roof decks, steps): not road
            for _lo, _hi, sp in ch.get("lod", ()):
                for m_, s_, n_ in sp:
                    if m_ == SOLID:
                        own[s_: s_ + n_] = True
            v = v[~own.reshape(-1, 3).any(axis=1)]
            nrm = np.cross(v[:, 1] - v[:, 0], v[:, 2] - v[:, 0])
            ln = np.linalg.norm(nrm, axis=1) + 1e-12
            up = (nrm[:, 1] / ln) > 0.9
            sel = up & (v[:, :, 0].max(1) > x0) & (v[:, :, 0].min(1) < x0 + nx * G) & (v[:, :, 2].max(1) > z0) & (v[:, :, 2].min(1) < z0 + nz * G)
            raster_tris(v[sel].astype(np.float64), x0, z0, nx, nz, ymax, ymin)
        ch = chunks[key]
        has_all = ymax > -1e8                       # keep only samples at least ERODE cells inside the road area (walls built on the kerb line are not overlaps)
        er = has_all.copy()
        for sh in range(1, a.erode + 1):
            for ax in (0, 1):
                er[tuple(slice(sh, None) if k == ax else slice(None) for k in (0, 1))] &= has_all[tuple(slice(0, -sh) if k == ax else slice(None) for k in (0, 1))]
                er[tuple(slice(0, -sh) if k == ax else slice(None) for k in (0, 1))] &= has_all[tuple(slice(sh, None) if k == ax else slice(None) for k in (0, 1))]
        ymax = np.where(er, ymax, -1e9)
        for bi, (lo, hi, spans) in enumerate(ch["lod"]):
            low = high = 0.0
            pos = None
            for m, s, n in spans:
                if m == SOLID or m not in ch["m"]:
                    continue
                t = verts(ch, m, s, n).reshape(-1, 3, 3).astype(np.float64)
                p, pw = sample_tris(t)
                if not len(p):
                    continue
                i = ((p[:, 0] - x0) / G).astype(int)
                j = ((p[:, 2] - z0) / G).astype(int)
                ok = (i >= 0) & (i < nx) & (j >= 0) & (j < nz)
                p, i, j, pw = p[ok], i[ok], j[ok], pw[ok]
                ym, yn = ymax[j, i], ymin[j, i]
                has = ym > -1e8
                d = p[:, 1] - ym
                dn = p[:, 1] - yn
                lowm = has & (((d > -0.3) & (d < a.clear)) | ((dn > -0.3) & (dn < a.clear)))
                highm = has & ~lowm & (d >= a.clear)
                low += pw[lowm].sum()
                high += pw[highm].sum()
                if lowm.any() and pos is None:
                    q = p[lowm][0]
                    pos = (round(float(q[0])), round(float(q[1]), 1), round(float(q[2])))
            if low > 0.5:
                per_b.append((low, key, bi, pos))
            tot["low"] += low
            tot["high"] += high
            tot["cells"] += 1
    print(f"chunks sampled: {len(pick)}   buildings: {tot['cells']}")
    print(f"building surface samples over road/pavement within {a.clear} m of it: {tot['low']:.0f} m2 (sample area, 0.5 m lattice)")
    print(f"  higher canopy / overhang samples:                                 {tot['high']:.0f} m2")
    print(f"buildings with >0.5 m2: {len(per_b)}")
    for low, key, bi, pos in sorted(per_b, reverse=True)[: a.top]:
        print(f"  {low:7.1f} m2  chunk {key} building {bi} first at x,y,z = {pos}")


if __name__ == "__main__":
    main()
