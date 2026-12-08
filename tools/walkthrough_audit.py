"""Visible building geometry you can walk through: mesh samples at body height that no collision wall covers.

    python3 tools/walkthrough_audit.py data/cache/world_s [--frac 0.1] [--reach 0.35] [--top 15]

Every vertical building triangle (all materials of a building except 3) is sampled on a 0.5 m lattice.  A sample between
0.3 m and 2.0 m above the terrain whose nearest collision wall (World.edges_near, the same data the walker and the cars use) is
further than --reach metres is something the player can walk through.  Reported by material and by building.
"""
import argparse
import math
import os
import pickle
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import world as W                                            # noqa: E402
from overlap_audit import sample_tris                        # noqa: E402


def seg_dist(x, y, segs):
    best = 1e9
    for ax, ay, bx, by in segs:
        dx, dy = bx - ax, by - ay
        l2 = dx * dx + dy * dy or 1e-9
        t = max(0.0, min(1.0, ((x - ax) * dx + (y - ay) * dy) / l2))
        best = min(best, math.hypot(x - ax - dx * t, y - ay - dy * t))
    return best


class Rings:
    """Point-in-building test over the world's building outlines (bbox prefilter + even-odd)."""
    def __init__(self, blds):
        self.b = [(b["bb"], b["ring"]) for b in blds]

    def inside(self, x, y):
        for (x0, y0, x1, y1), r in self.b:
            if x < x0 or x > x1 or y < y0 or y > y1:
                continue
            ins, j = False, len(r) - 1
            for i in range(len(r)):
                if (r[i][1] > y) != (r[j][1] > y) and x < (r[j][0] - r[i][0]) * (y - r[i][1]) / ((r[j][1] - r[i][1]) or 1e-9) + r[i][0]:
                    ins = not ins
                j = i
            if ins:
                return True
        return False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("world")
    ap.add_argument("--frac", type=float, default=0.1)
    ap.add_argument("--reach", type=float, default=0.35)
    ap.add_argument("--top", type=int, default=15)
    a = ap.parse_args()
    w = W.World(a.world)
    chunks = pickle.load(open(os.path.join(a.world, "chunks.pkl"), "rb"))["chunks"]
    mm = np.memmap(os.path.join(a.world, "meshes.bin"), dtype=np.uint8, mode="r")
    rings = Rings(w.buildings)
    by_mat, per_b, nb = {}, [], 0
    for key, ch in sorted(chunks.items()):
        if not ch or not ch.get("lod") or ((key[0] * 7919 + key[1] * 104729) % 1000) >= a.frac * 1000:
            continue
        for bi, (lo, hi, spans) in enumerate(ch["lod"]):
            nb += 1
            tot, first = 0.0, None
            for m, s, n in spans:
                if m == 3 or m not in ch["m"]:
                    continue
                off, _ = ch["m"][m]
                t = np.frombuffer(mm[off + s * 12: off + (s + n) * 12], dtype=np.float32).reshape(-1, 3, 3).astype(np.float64)
                nrm = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
                ln = np.linalg.norm(nrm, axis=1) + 1e-12
                t = t[np.abs(nrm[:, 1] / ln) < 0.3]
                if not len(t):
                    continue
                p, pw = sample_tris(t)
                cnt = 0.0
                for (x, y3, z), wgt in zip(p, pw):
                    g = w.th(x, z)
                    if not 0.3 < y3 - g < 2.0:
                        continue
                    if seg_dist(x, z, w.edges_near(x, z, a.reach + 0.05)) > a.reach and not rings.inside(x, z):
                        cnt += wgt
                        if first is None:
                            first = (round(x), round(y3, 1), round(z))
                tot += cnt
                by_mat[m] = by_mat.get(m, 0.0) + cnt
            if tot > 0.5:
                per_b.append((tot, key, bi, first))
    print(f"buildings: {nb}   with walk-through geometry (>0.5 m2): {len(per_b)}")
    print("m2 by material:", {k: round(v) for k, v in sorted(by_mat.items())})
    for tot, key, bi, first in sorted(per_b, reverse=True)[: a.top]:
        print(f"  {tot:7.1f} m2 chunk {key} building {bi} first at {first}")


if __name__ == "__main__":
    main()
