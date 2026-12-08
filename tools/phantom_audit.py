"""Phantom colliders: collision posts / lamps with nothing drawn at their position.

    python3 tools/phantom_audit.py data/cache/world_s [--reach 0.8] [--top 25]

For every collision post (World.pgrid entries other than trees) the chunk meshes (all materials) are searched for a triangle
that reaches more than 12 cm above the ground within radius + --reach metres.  A post with none is invisible but solid.
Output: counts by radius/height class, and the first positions.
"""
import argparse
import os
import pickle
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
import world as W                                            # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("world")
    ap.add_argument("--reach", type=float, default=0.8)
    ap.add_argument("--top", type=int, default=25)
    a = ap.parse_args()
    w = W.World(a.world)
    chunks = pickle.load(open(os.path.join(a.world, "chunks.pkl"), "rb"))["chunks"]
    mm = np.memmap(os.path.join(a.world, "meshes.bin"), dtype=np.uint8, mode="r")
    cx_ = {}
    for key, ch in chunks.items():
        if not ch:
            continue
        pts = []
        for m, (off, n) in ch["m"].items():
            t = np.frombuffer(mm[off: off + n * 12], dtype=np.float32).reshape(-1, 3, 3)
            gnd = w.th_v(t[:, :, 0].mean(1), t[:, :, 2].mean(1))
            t = t[t[:, :, 1].max(1) - gnd > 0.12]                     # anything standing above the ground (a kerb is 0.12)
            if len(t):
                pts.append(np.stack([t[:, :, 0].mean(1), t[:, :, 2].mean(1), t[:, :, 0].min(1), t[:, :, 0].max(1), t[:, :, 2].min(1), t[:, :, 2].max(1)], 1))
        cx_[key] = np.concatenate(pts) if pts else np.zeros((0, 6))
    CH = 120.0
    bad, tot = [], 0
    cg = w.cg
    seen = set()
    for cell in list(dict.values(w.pgrid)):
        for e in cell:
            x, y, r, lo, hi = e[:5]
            if r >= 0.45 and hi - lo > 4.0 and w.tree_info(x, y):
                continue                                          # runtime trees are not in the meshes
            if (x, y) in seen:
                continue
            seen.add((x, y))
            tot += 1
            kx, kz = int(x // CH), int(y // CH)
            ok = False
            rr = r + a.reach
            for dx in (-1, 0, 1):
                for dz in (-1, 0, 1):
                    q = cx_.get((kx + dx, kz + dz))
                    if q is None or not len(q):
                        continue
                    if ((q[:, 2] < x + rr) & (q[:, 3] > x - rr) & (q[:, 4] < y + rr) & (q[:, 5] > y - rr)).any():
                        ok = True
                        break
                if ok:
                    break
            if not ok:
                bad.append((round(r, 2), round(hi - lo, 1), round(x), round(y)))
    print(f"colliders checked: {tot}   with nothing drawn near: {len(bad)}")
    cls = {}
    for r, h, x, y in bad:
        k = (r, h)
        cls[k] = cls.get(k, 0) + 1
    for (r, h), n in sorted(cls.items(), key=lambda kv: -kv[1])[:15]:
        print(f"  r={r:<5} height={h:<5} x{n}")
    for r, h, x, y in bad[: a.top]:
        print(f"  r={r} h={h} at {x},{y}")


if __name__ == "__main__":
    main()
