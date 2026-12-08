"""Standing props you can walk through: non-building mesh above 0.3 m with no collision post or wall nearby.

    python3 tools/propwalk_audit.py data/cache/world_s [--frac 0.2] [--top 20] [--reach 1.0]

Takes every vertical triangle of the chunk meshes that is not part of a building (material spans of chunk["lod"] are skipped),
0.3-2.0 m above the terrain, outside all building outlines, and asks whether any collision post (World.points_near, radius + reach)
or wall (World.edges_near) is within reach.  Uncovered samples are grouped in 4 m cells; the heaviest cells are listed with the
materials involved so the owning builder (furniture, fill, rail, quays, ...) can be found.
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
from walkthrough_audit import Rings, seg_dist                # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("world")
    ap.add_argument("--frac", type=float, default=0.2)
    ap.add_argument("--reach", type=float, default=1.0)
    ap.add_argument("--top", type=int, default=20)
    a = ap.parse_args()
    w = W.World(a.world)
    rings = Rings(w.buildings)
    chunks = pickle.load(open(os.path.join(a.world, "chunks.pkl"), "rb"))["chunks"]
    mm = np.memmap(os.path.join(a.world, "meshes.bin"), dtype=np.uint8, mode="r")
    cells, total, kinds = {}, 0.0, {}
    for key, ch in sorted(chunks.items()):
        if not ch or ((key[0] * 7919 + key[1] * 104729) % 1000) >= a.frac * 1000:
            continue
        for m, (off, n) in ch["m"].items():
            own = np.zeros(n, bool)
            for _lo, _hi, sp in ch.get("lod", ()):
                for m_, s_, n_ in sp:
                    if m_ == m:
                        own[s_: s_ + n_] = True
            t = np.frombuffer(mm[off: off + n * 12], dtype=np.float32).reshape(-1, 3, 3).astype(np.float64)
            t = t[~own.reshape(-1, 3).any(axis=1)]
            nrm = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
            ln = np.linalg.norm(nrm, axis=1) + 1e-12
            span = t[:, :, 1].max(1) - t[:, :, 1].min(1)
            t = t[(np.abs(nrm[:, 1] / ln) < 0.5) & (span > 0.2)]
            if not len(t):
                continue
            p, pw = sample_tris(t, 0.4)
            for (x, y3, z), wg in zip(p, pw):
                if not 0.3 < y3 - w.th(x, z) < 2.0:
                    continue
                if seg_dist(x, z, w.edges_near(x, z, a.reach)) <= a.reach:
                    continue
                if any(math.hypot(x - q[0], z - q[1]) <= q[2] + a.reach for q in w.points_near(x, z, a.reach + 1.5)):
                    continue
                if rings.inside(x, z):
                    continue
                cat = "water" if w.surface(x, z) == 3 else "deck" if w.deck_h(x, z) is not None else "ground"
                kinds[cat] = kinds.get(cat, 0.0) + wg
                c = cells.setdefault((int(x // 4), int(z // 4)), [0.0, {}])
                c[0] += wg
                c[1][m] = c[1].get(m, 0.0) + wg
                total += wg
    print(f"uncovered prop surface: {total:.0f} m2 in {len(cells)} 4 m cells   by place: { {k: round(v) for k, v in kinds.items()} }")
    for (cx, cz), (ar, ms) in sorted(cells.items(), key=lambda kv: -kv[1][0])[: a.top]:
        print(f"  {ar:6.1f} m2 near x={cx * 4 + 2} z={cz * 4 + 2}  mats {({k: round(v, 1) for k, v in ms.items()})}")


if __name__ == "__main__":
    main()
